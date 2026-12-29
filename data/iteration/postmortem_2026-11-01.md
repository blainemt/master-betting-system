# Miss post-mortem — 2026-11-01 PT

Counterfactual calibrator trained only before 2026-11-01; Model is archived raw probability. Book is explicit captured market_nv only; saved book_nb is derived and separate. Live p/q are separate, excluded from pregame calibration.

Confirmed retained receipts only. No Nov 1/2 Dabble submission receipt exists in real_entries.jsonl; saved Dabble lists/slips are unverified proposals. Actual historical Dabble payout inputs remain unavailable.

No distribution/selector change promoted. Earlier-slate forensics cutoff repaired; R14 and revised-player-prior candidates fail OOS/price gates. Repeated-leg rates are descriptive, not independent trials.

## Kalshi receipt and near-miss forensics

| Ticket | Live | Legs | W / L / other | Official | Stake | Return |
|---|---|---:|---|---|---:|---:|
| kalshi_nfl_n1000_2026-11-01_receipt | False | 39 | 28 / 11 / 0 | no | $1.8667 | 0.0 |
| kalshi_nfl_n250_2026-11-01_receipt | False | 31 | 21 / 10 / 0 | no | $1.9423 | 0.0 |
| kalshi_nfl_n500_2026-11-01_receipt | False | 37 | 27 / 10 / 0 | no | $1.8966 | 0.0 |
| kalshi_day2_b_2026-11-01_receipt | False | 35 | 26 / 9 / 0 | no | $1.4931 | 0.0 |
| kalshi_day2_c_2026-11-01_receipt | False | 33 | 27 / 6 / 0 | no | $1.4977 | 0.0 |
| kalshi_nfl_alta_2026-11-01_receipt | False | 37 | 27 / 10 / 0 | no | $1.8876 | 0.0 |
| kalshi_nfl_altb_2026-11-01_receipt | False | 34 | 25 / 9 / 0 | no | $1.9372 | 0.0 |
| kalshi_nfl_altc_2026-11-01_receipt | False | 35 | 25 / 10 / 0 | no | $1.7992 | 0.0 |
| kalshi_nfl_td1_2026-11-01_receipt | False | 11 | 6 / 5 / 0 | no | $2.6259 | 0.0 |

## pregame leg-type bust rates

Ticket instances: 185, {'win': 136, 'loss': 49}; distinct contracts: 68. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|
| nba / PROP:player_rebounds / over | 8 | 0 | 0.0% | 14.8% |
| nba / PROP:player_threes / over | 1 | 0 | 0.0% | 14.3% |
| nfl / PROP:player_pass_yds / over | 16 | 3 | 18.8% | 17.0% |
| nfl / PROP:player_reception_yds / over | 115 | 28 | 24.3% | 15.4% |
| nfl / PROP:player_rush_yds / over | 34 | 13 | 38.2% | 13.8% |
| nfl / PROP:player_touchdowns / over | 11 | 5 | 45.5% | — |

## live leg-type bust rates

Ticket instances: 0, {}; distinct contracts: 0. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|

## confident_pregame_80plus

{"n": 84, "results": {"win": 56, "loss": 25, "null": 2, "void": 1}, "miss_causes": {"market qualification": 8, "noise": 15, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Efton Chism / PROP:player_receptions / under 2.5 | 82.1% | 82.1% | 59.3% | 5.0 | market qualification | Model exceeds captured same-contract books by 22.8pp; no one-night adjustment. |
| Efton Chism III / PROP:player_receptions / under 3.5 | 93.3% | 93.3% | 79.7% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Efton Chism III / PROP:player_receptions / under 4.5 | 97.8% | 97.8% | 91.5% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Efton Chism III / PROP:player_receptions / under 2.5 | 82.1% | 82.1% | 59.3% | 5.0 | market qualification | Model exceeds captured same-contract books by 22.8pp; no one-night adjustment. |
| Ladd McConkey / PROP:player_reception_yds / under 49.5 | 85.5% | 85.5% | 53.9% | 86.0 | market qualification | Model exceeds captured same-contract books by 31.6pp; no one-night adjustment. |
| Wan'Dale Robinson / PROP:player_receptions / under 5.5 | 89.8% | 89.8% | 52.6% | 6.0 | market qualification | Model exceeds captured same-contract books by 37.2pp; no one-night adjustment. |
| Courtland Sutton / PROP:player_receptions / under 3.5 | 85.1% | 85.1% | 54.9% | 4.0 | market qualification | Model exceeds captured same-contract books by 30.2pp; no one-night adjustment. |
| Travis Kelce / PROP:player_receptions / under 4.5 | 81.5% | 81.5% | 54.2% | 5.0 | market qualification | Model exceeds captured same-contract books by 27.2pp; no one-night adjustment. |
| Efton Chism III / PROP:player_receptions / under 2.5 | 82.1% | 82.1% | 50.1% | 5.0 | market qualification | Model exceeds captured same-contract books by 32.0pp; no one-night adjustment. |
| Anthony Black / PROP:player_rebounds / under 7.5 | 95.0% | 92.3% | 93.5% | 8.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 19.7; association only. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 91.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Aaron Jones / PROP:player_rush_yds / over 28.5 | 84.5% | 84.5% | 50.7% | 22.0 | market qualification | Model exceeds captured same-contract books by 33.8pp; no one-night adjustment. |
| Day'Ron Sharpe / PROP:player_rebounds / under 10.5 | 83.8% | 77.4% | 74.7% | 13.0 | minutes/TOI | Observed 26.0 versus strictly earlier-slate mean 21.2; association only. |
| Keon Coleman / PROP:player_reception_yds / over 9.5 | 91.5% | 91.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Chris Godwin Jr. / PROP:player_reception_yds / over 9.5 | 83.5% | 83.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |

## confident_frozen_v1_80plus

{"n": 63, "results": {"win": 51, "loss": 12}, "miss_causes": {"noise": 12}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Keon Coleman / PROP:player_reception_yds / over 9.5 | 91.5% | 91.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 91.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Chris Godwin Jr. / PROP:player_reception_yds / over 9.5 | 83.5% | 83.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Zay Flowers / PROP:player_receptions / over 2.5 | 81.9% | 81.9% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| Baker Mayfield / PROP:player_pass_yds / over 124.5 | 81.5% | 81.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Zay Flowers / PROP:player_reception_yds / over 39.5 | 80.5% | 80.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Payton Pritchard / PROP:player_threes / over 0.5 | 82.9% | 65.3% | — | 0.0 | noise | One outcome does not prove a systematic cause. |

## best20

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## all_frozen_less_contracts

{"n": 50, "results": {"loss": 16, "win": 34}, "miss_causes": {"minutes/TOI": 7, "noise": 9}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Anthony Black / PROP:player_points_rebounds_assists / under 21.5 | 79.5% | 73.1% | — | 34.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 19.7; association only. |
| Desmond Bane / PROP:player_threes / under 3.5 | 73.3% | 70.0% | — | 5.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 29.9; association only. |
| Jayson Tatum / PROP:player_points_rebounds_assists / under 42.5 | 59.5% | 63.9% | — | 43.0 | noise | One outcome does not prove a systematic cause. |
| Paul George / PROP:player_points_rebounds_assists / under 26.5 | 51.5% | 60.6% | — | 31.0 | noise | One outcome does not prove a systematic cause. |
| Paul George / PROP:player_threes / under 2.5 | 51.4% | 60.5% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| Paul George / PROP:player_assists / under 3.5 | 54.8% | 58.6% | 53.1% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Michael Porter Jr. / PROP:player_points_rebounds_assists / under 31.5 | 70.0% | 68.5% | — | 35.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 30.8; association only. |
| Aaron Nesmith / PROP:player_points_rebounds_assists / under 17.5 | 68.3% | 67.8% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Andrew Nembhard / PROP:player_threes / under 2.5 | 67.1% | 67.2% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Kelly Oubre Jr. / PROP:player_threes / under 1.5 | 64.9% | 66.3% | — | 2.0 | noise | One outcome does not prove a systematic cause. |
| Julius Randle / PROP:player_threes / under 1.5 | 64.7% | 66.2% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Nolan Traore / PROP:player_threes / under 1.5 | 63.6% | 65.7% | — | 4.0 | minutes/TOI | Observed 30.0 versus strictly earlier-slate mean 20.1; association only. |
| Day'Ron Sharpe / PROP:player_assists / under 2.5 | 67.4% | 63.2% | 56.7% | 4.0 | minutes/TOI | Observed 26.0 versus strictly earlier-slate mean 21.2; association only. |
| Nolan Traore / PROP:player_assists / under 4.5 | 69.8% | 60.4% | 51.2% | 6.0 | minutes/TOI | Observed 30.0 versus strictly earlier-slate mean 20.1; association only. |
| Jarace Walker / PROP:player_threes / under 1.5 | 50.6% | 60.2% | — | 2.0 | noise | One outcome does not prove a systematic cause. |
| Noah Clowney / PROP:player_points / under 7.5 | 42.4% | 54.5% | 50.3% | 8.0 | minutes/TOI | Observed 24.0 versus strictly earlier-slate mean 20.1; association only. |

## carryover_real_ticket:234

{"n": 39, "results": {"loss": 11, "win": 28}, "miss_causes": {"noise": 11}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 81.5% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:235

{"n": 31, "results": {"loss": 10, "win": 21}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 81.5% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 91.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:236

{"n": 37, "results": {"loss": 10, "win": 27}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 81.5% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 91.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:237

{"n": 35, "results": {"win": 26, "loss": 9}, "miss_causes": {"noise": 9}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 81.5% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 9.5 | 91.5% | 91.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:238

{"n": 33, "results": {"win": 27, "loss": 6}, "miss_causes": {"noise": 6}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 9.5 | 91.5% | 91.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:239

{"n": 37, "results": {"loss": 10, "win": 27}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 81.5% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:240

{"n": 34, "results": {"win": 25, "loss": 9}, "miss_causes": {"noise": 9}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Chris Godwin Jr. / PROP:player_reception_yds / over 9.5 | 83.5% | 83.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:241

{"n": 35, "results": {"win": 25, "loss": 10}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 85.5% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 83.5% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 85.5% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 81.5% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 89.5% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 84.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 83.5% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 81.5% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 82.5% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 85.5% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:242

{"n": 11, "results": {"win": 6, "loss": 5}, "miss_causes": {"noise": 5}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Javonte Williams / PROP:player_touchdowns / over 0.5 | — | — | — | None | noise | One outcome does not prove a systematic cause. |
| Bijan Robinson / PROP:player_touchdowns / over 0.5 | — | — | — | None | noise | One outcome does not prove a systematic cause. |
| Chase Brown / PROP:player_touchdowns / over 0.5 | — | — | — | None | noise | One outcome does not prove a systematic cause. |
| Kenneth Walker III / PROP:player_touchdowns / over 0.5 | — | — | — | None | noise | One outcome does not prove a systematic cause. |
| Rhamondre Stevenson / PROP:player_touchdowns / over 0.5 | — | — | — | None | noise | One outcome does not prove a systematic cause. |

## unverified_dabble_props16_proposal

{"n": 16, "results": {"win": 10, "loss": 6}, "miss_causes": {"noise": 4, "minutes/TOI": 1, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Travis Kelce / PROP:player_receptions / under 4.5 | — | — | 54.2% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Leon Draisaitl / PROP:player_points / under 1.5 | — | — | — | 2.0 | noise | One outcome does not prove a systematic cause. |
| Garrett Wilson / PROP:player_receptions / under 5.5 | — | — | 51.8% | 6.0 | noise | One outcome does not prove a systematic cause. |
| Desmond Bane / PROP:player_threes / under 3.5 | 73.3% | 70.0% | — | 5.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 29.9; association only. |
| Clayton Keller / PROP:player_points / under 1.5 | 71.7% | 70.1% | 71.0% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Blake Corum / PROP:player_rush_yds / under 47.5 | 72.5% | 72.5% | 51.5% | 73.0 | market qualification | Model exceeds captured same-contract books by 21.0pp; no one-night adjustment. |

## Additional exact-contract resolutions

Book actuals remain unknown; venue binary results come from uniquely matched retained pregame tickers.

| Player / market | Model | Calibrated | Book | Result | Actual |
|---|---:|---:|---:|---|---|
| Omar Cooper Jr. / PROP:player_reception_yds 14.5 | 83.5% | 83.5% | — | loss | unknown |
