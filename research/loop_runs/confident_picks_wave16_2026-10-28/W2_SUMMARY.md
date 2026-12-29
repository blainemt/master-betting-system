# Wave16 W2 placeable expansion

ML, SPREAD (including NHL puck lines), and TOTAL already enter the production placeable builder for NBA/NHL/NFL. confident_picks_rebuild consumes that builder; no missing market kind was found. No admission or estimator changes were needed.

Offline cached inventory; no live validation, network calls, orders, or Odds API credits consumed. Existing retired NBA/NHL artifacts remain excluded. Counts may overlap across cached sources. All gate columns are cumulative. For non-props, confirmation is not applicable, so pass confirmed equals pass gap.

| Date | Sport/market | Candidates | Scored | Pass 89 | Pass 90 | Pass gap | Pass confirmed | Admitted |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-28 | nba|ML | 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nba|SPREAD | 1509 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nba|TOTAL | 1389 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|ML | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|SPREAD | 64 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|TOTAL | 140 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nfl|ML | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nfl|SPREAD | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nfl|TOTAL | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nba|ML | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nba|SPREAD | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nba|TOTAL | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|ML | 22 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|SPREAD | 176 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|TOTAL | 375 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|ML | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|SPREAD | 100 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|TOTAL | 76 | 0 | 0 | 0 | 0 | 0 | 0 |

Today: 0 admitted non-prop observations. No paper HC tickets; conditional rebuild was not triggered because no non-prop leg admits.

Result: EMPTY for both dates. October 28: 3,134 observations, all excluded because NBA/NHL artifacts are retired. October 29: 757 observations; 579 retired NBA/NHL, 102 missing supported game forecasts, 76 missing supported total models. Zero supported model scores; zero admissions. No paper HC rebuild triggered. Model %, ask, and mid are explicit per-observation JSON fields; unavailable mids remain null. Mid never supplies confidence.

Validation: 53 tests passed (Wave16 model-vs-mid regression, Wave15 game-market integration, and canonical parlay rules). No paid services used; Odds API credits consumed: 0; Treg spend: $0.00. Local commit only.

The JSON records source counts and model exclusion reasons for every cohort. Rules remain Model ≥89%, ask ≤90¢, model-minus-ask gap ≤15 points, with existing participation and NBA prop YES requirements unchanged.
