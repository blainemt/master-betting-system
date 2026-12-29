# NFL pending audit — 2026-10-23

Audited 2026-10-28. All 38 target rows explicitly classified; no unsupported grades or voids written.

## Evidence and scope

Local ESPN summary: `data/raw/nfl_box/401873010.json` (SHA256 `e7749fc5d3a67419c6ff8753c29b4ae09808119167adbf2c77e4dcbd2e82ae80`).
Source: https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873010
Stored event: final, Chicago Bears 30–24 New England Patriots. Used local boxscore only; no paid requests.
The local NFL box lists statistical contributors, not a complete snap/participation ledger. Absence does not prove DNP. No target row has an injury: Out flag. `models/real_voids.participation` absence heuristic is insufficient for NFL special-teams/backup players; it was not used to void these rows.

Before/after pending: Oct 23 **38 → 38**; Oct 30 **37 → 49** (49 expected in prompt; 37 observed initially, 49 at final check). A concurrent writer changed the future-row snapshot during the audit; a full-row digest check detected the change. This task opened the database read-only and made no database writes. All 49 Oct-30 rows have result NULL; future and correctly ungraded. No NBA/NHL work.

## Row classifications

| ID | Player | Market | Side / line | Classification | Evidence / next requirement |
|---|---|---|---|---|---|
| 46803 | Zavion Thomas | PROP:player_reception_yds | over 0.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 46833 | Zavion Thomas | PROP:player_receptions | over 0.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 46902 | Jaylon Johnson | PROP:player_assists | over 0.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 46970 | Austin Booker | PROP:player_assists | under 1.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 47020 | Roschon Johnson | PROP:player_reception_yds | over 7.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48193 | Mack Hollins | PROP:player_receptions | under 4.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48194 | Mack Hollins | PROP:player_reception_yds | under 56.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48195 | Romeo Doubs | PROP:player_reception_yds | under 44.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48276 | Jahdae Walker | PROP:player_reception_yds | under 10.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48308 | Sam Roush | PROP:player_receptions | over 0.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48344 | Jahdae Walker | PROP:player_receptions | over 0.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48346 | Cameron Latu | PROP:player_reception_yds | under 0.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48380 | Sam Roush | PROP:player_reception_yds | under 5.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48394 | Roschon Johnson | PROP:player_receptions | under 1.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48416 | Dillon Thieneman | PROP:player_assists | under 3.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48429 | Cairo Santos | PROP:player_goals | over 1.5 | wrong_sport_market | Generic goals maps to NHL, not NFL field goals. Kicking FG exists (Santos 3/4, Borregales 1/1); require source market confirmation. |
| 48440 | Robert Spillane | PROP:player_assists | over 3.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48442 | Jahdae Walker | PROP:targets6 | over 1.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48481 | Christian Gonzalez | PROP:player_assists | over 0.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48491 | Devin Bush | PROP:player_assists | under 3.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48516 | Grady Jarrett | PROP:player_assists | under 1.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48524 | Chicago Bears | PROP:player_points | over 26.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48535 | Andy Borregales | PROP:player_goals | under 1.5 | wrong_sport_market | Generic goals maps to NHL, not NFL field goals. Kicking FG exists (Santos 3/4, Borregales 1/1); require source market confirmation. |
| 48554 | Zavion Thomas | PROP:targets6 | under 1.5 | ungradable_missing_box_stat | Participation visible in kick returns/rushing/defense, but no receiving row for requested REC/YDS/TGTS; missing is not an explicit zero. |
| 48561 | New England Patriots | PROP:player_points | over 23.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48603 | Romeo Doubs | PROP:player_receptions | under 2.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48637 | James Lynch | PROP:player_assists | over 1.5 | wrong_sport_market | NFL defender; generic assists mapping is NBA/NHL only. Could mean assisted tackles; require original market semantics before using TOT−SOLO. |
| 48676 | Tyson Bagent | PROP:player_pass_yds | over 157.5 | ungradable_missing_box_stat | No matching statistical row; cannot distinguish active zero from DNP/Out. Need snap/participation or official inactive evidence before grading/voiding. |
| 48685 | Caleb Williams & Drake Maye | PROP:player_rush_yds | under 52.5 | awaiting_source | Combined-player rushing market needs source aggregation/participation rules. Saved yards: Williams 18 + Maye 26 = 44; Swift 78 + Stevenson 22 = 100. No automatic single-player lookup. |
| 48692 | D'Andre Swift & Rhamondre Stevenson | PROP:player_rush_yds | under 109.5 | awaiting_source | Combined-player rushing market needs source aggregation/participation rules. Saved yards: Williams 18 + Maye 26 = 44; Swift 78 + Stevenson 22 = 100. No automatic single-player lookup. |
| 48699 | Drake Maye | PROP:player_points | over 20.25 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48700 | Caleb Williams | PROP:player_points | over 19.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48703 | A.J. Brown | PROP:player_points | over 15 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48704 | Luther Burden III | PROP:player_points | over 13 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48705 | Rome Odunze | PROP:player_points | over 10.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48706 | Colston Loveland | PROP:player_points | over 10.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48707 | D'Andre Swift | PROP:player_points | over 16 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |
| 48708 | Rhamondre Stevenson | PROP:player_points | over 12.5 | awaiting_source | Team total or fantasy-points alias is ambiguous. Require original market and scoring rules; do not substitute game score or NBA PTS. |

## Disposition

awaiting_source: 12, ungradable_missing_box_stat: 16, wrong_sport_market: 10.
All unresolved rows retain result NULL. This report is the explicit classification; no missing statistic was invented. Revisit with original Dabble market definitions, official inactive/snap records, or a boxscore with explicit zero statistics.

## Validation

`SCHEDULER=0 python3 -m pytest -q tests/test_dabble_pricing.py tests/test_app_picks.py tests/test_picks.py`: 23 passed.
