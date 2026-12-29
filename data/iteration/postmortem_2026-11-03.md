# Miss post-mortem — 2026-11-03 PT

Counterfactual calibrator trained only before 2026-11-03; Model is archived raw probability. Book is explicit captured market_nv only; saved book_nb is derived and separate. Live p/q are separate, excluded from pregame calibration.

Confirmed retained receipts only. All delivered Dabble slips are real bets per Blaine; see dabble_2026-11-04/dabble_slips_summary.json. Missing stakes/adjusted payouts remain unknown.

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

{"n": 2, "results": {"loss": 1, "win": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Anthony Cirelli / PROP:player_shots_on_goal / under 2.5 | 81.2% | 70.9% | 72.9% | 5.0 | noise | One outcome does not prove a systematic cause. |

## confident_frozen_v1_80plus

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## best20

{"n": 20, "results": {"loss": 6, "win": 14}, "miss_causes": {"noise": 6}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Jack Eichel / PROP:player_points / under 1.5 | 72.4% | 66.6% | 67.3% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Jack Hughes / PROP:player_points / under 1.5 | 71.4% | 65.3% | 65.7% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Tommy Novak / PROP:player_shots_on_goal / under 2.5 | 75.9% | 67.2% | 68.4% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Blake Coleman / PROP:player_shots_on_goal / over 1.5 | 59.2% | 55.7% | 56.9% | 1.0 | noise | One outcome does not prove a systematic cause. |
| Moritz Seider / PROP:player_shots_on_goal / over 1.5 | 58.1% | 55.3% | 56.6% | 1.0 | noise | One outcome does not prove a systematic cause. |
| Shea Theodore / PROP:player_shots_on_goal / over 1.5 | 58.4% | 52.2% | 53.5% | 0.0 | noise | One outcome does not prove a systematic cause. |

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## all_frozen_less_contracts

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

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
