# Wave12 exhaustive scarcity counterfactuals

Source: `w8_scarcity.json`; as of 2026-10-28T19:00:00+00:00; 4486 retained rows.
SHA256: `0d090dd73af6e66bf4d5fa395909fa3b9886b8857bffb07b35cab97581b62ffc`.

Reproduce: `python3 -m research.cal89.counterfactuals`. No database or production writes.

All 18 floor/ask/gap combinations are enumerated. Ask 100¢ and gap 20pp are stress tests, not recommendations. Counts are contracts, not independent players or tickets. Full = remaining current leg gates. NHL upper = remove only missing NHL lineup rejection, preserving explicit OUT and every other gate; it is an optimistic bound for both future confirmed lines and a projected-lines policy, not evidence that any named row is projected or confirmed. No ticket, joint probability, EV, quote freshness or execution gate is evaluated.

| Floor | Ask cap | Gap pp | All numeric (Δ) | NBA props / YES | NHL props | Full | NHL lineup upper |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 87% | 90% | 15 | 35 (+7) | 1 / 1 | 34 | 0 | 34 |
| 87% | 90% | 20 | 38 (+10) | 1 / 1 | 37 | 0 | 37 |
| 87% | 93% | 15 | 56 (+28) | 4 / 4 | 52 | 0 | 52 |
| 87% | 93% | 20 | 59 (+31) | 4 / 4 | 55 | 0 | 55 |
| 87% | 100% | 15 | 161 (+133) | 60 / 38 | 101 | 0 | 101 |
| 87% | 100% | 20 | 164 (+136) | 60 / 38 | 104 | 0 | 104 |
| 89% | 90% | 15 | 28 (+0) | 0 / 0 | 28 | 0 | 28 |
| 89% | 90% | 20 | 31 (+3) | 0 / 0 | 31 | 0 | 31 |
| 89% | 93% | 15 | 46 (+18) | 1 / 1 | 45 | 0 | 45 |
| 89% | 93% | 20 | 49 (+21) | 1 / 1 | 48 | 0 | 48 |
| 89% | 100% | 15 | 134 (+106) | 40 / 26 | 94 | 0 | 94 |
| 89% | 100% | 20 | 137 (+109) | 40 / 26 | 97 | 0 | 97 |
| 90% | 90% | 15 | 27 (-1) | 0 / 0 | 27 | 0 | 27 |
| 90% | 90% | 20 | 30 (+2) | 0 / 0 | 30 | 0 | 30 |
| 90% | 93% | 15 | 45 (+17) | 1 / 1 | 44 | 0 | 44 |
| 90% | 93% | 20 | 48 (+20) | 1 / 1 | 47 | 0 | 47 |
| 90% | 100% | 15 | 121 (+93) | 28 / 19 | 93 | 0 | 93 |
| 90% | 100% | 20 | 124 (+96) | 28 / 19 | 96 | 0 | 96 |

## Composition audit

| Floor / ask / gap | Cohort | Players | Games | Numeric calibration labels |
|---|---|---:|---:|---|
| 87% / 90% / 15% | nba_props | 1 | 1 | {"book_strike": 1} |
| 87% / 90% / 15% | nhl_props | 34 | 4 | {"raw-uncalibrated": 34} |
| 87% / 90% / 20% | nba_props | 1 | 1 | {"book_strike": 1} |
| 87% / 90% / 20% | nhl_props | 36 | 4 | {"raw-uncalibrated": 37} |
| 87% / 93% / 15% | nba_props | 4 | 3 | {"book_strike": 4} |
| 87% / 93% / 15% | nhl_props | 52 | 4 | {"raw-uncalibrated": 52} |
| 87% / 93% / 20% | nba_props | 4 | 3 | {"book_strike": 4} |
| 87% / 93% / 20% | nhl_props | 53 | 4 | {"raw-uncalibrated": 55} |
| 87% / 100% / 15% | nba_props | 46 | 12 | {"book_strike": 60} |
| 87% / 100% / 15% | nhl_props | 90 | 4 | {"raw-uncalibrated": 101} |
| 87% / 100% / 20% | nba_props | 46 | 12 | {"book_strike": 60} |
| 87% / 100% / 20% | nhl_props | 90 | 4 | {"raw-uncalibrated": 104} |
| 89% / 90% / 15% | nba_props | 0 | 0 | {} |
| 89% / 90% / 15% | nhl_props | 28 | 4 | {"raw-uncalibrated": 28} |
| 89% / 90% / 20% | nba_props | 0 | 0 | {} |
| 89% / 90% / 20% | nhl_props | 30 | 4 | {"raw-uncalibrated": 31} |
| 89% / 93% / 15% | nba_props | 1 | 1 | {"book_strike": 1} |
| 89% / 93% / 15% | nhl_props | 45 | 4 | {"raw-uncalibrated": 45} |
| 89% / 93% / 20% | nba_props | 1 | 1 | {"book_strike": 1} |
| 89% / 93% / 20% | nhl_props | 46 | 4 | {"raw-uncalibrated": 48} |
| 89% / 100% / 15% | nba_props | 34 | 12 | {"book_strike": 40} |
| 89% / 100% / 15% | nhl_props | 84 | 4 | {"raw-uncalibrated": 94} |
| 89% / 100% / 20% | nba_props | 34 | 12 | {"book_strike": 40} |
| 89% / 100% / 20% | nhl_props | 84 | 4 | {"raw-uncalibrated": 97} |
| 90% / 90% / 15% | nba_props | 0 | 0 | {} |
| 90% / 90% / 15% | nhl_props | 27 | 4 | {"raw-uncalibrated": 27} |
| 90% / 90% / 20% | nba_props | 0 | 0 | {} |
| 90% / 90% / 20% | nhl_props | 29 | 4 | {"raw-uncalibrated": 30} |
| 90% / 93% / 15% | nba_props | 1 | 1 | {"book_strike": 1} |
| 90% / 93% / 15% | nhl_props | 44 | 4 | {"raw-uncalibrated": 44} |
| 90% / 93% / 20% | nba_props | 1 | 1 | {"book_strike": 1} |
| 90% / 93% / 20% | nhl_props | 45 | 4 | {"raw-uncalibrated": 47} |
| 90% / 100% / 15% | nba_props | 23 | 11 | {"book_strike": 28} |
| 90% / 100% / 15% | nhl_props | 84 | 4 | {"raw-uncalibrated": 93} |
| 90% / 100% / 20% | nba_props | 23 | 11 | {"book_strike": 28} |
| 90% / 100% / 20% | nhl_props | 84 | 4 | {"raw-uncalibrated": 96} |
