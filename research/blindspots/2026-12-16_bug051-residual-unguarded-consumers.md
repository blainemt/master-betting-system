# BUG-051 follow-up: planner guard works, but other consumers of nhl_<date>.json are unguarded and the guard can fail silently

Date: 2026-12-16, pass 167 (12:20 PM PT). Responsible: Bugs (R-49 generator fix is still held). Also: Dabble Picks owner via the Dabble builder.

## Verified
- Root cause confirmed in models/v2/nhl/predict_daily.py line 73. out.setdefault(normalized, ...) keeps the first skater's display and athlete_id, then entry['markets'][key] is overwritten by the next same-name skater's distribution. So the athlete_id says one player while the pmf belongs to the other.
- The planner guard (96c3966f7) works. 2026-12-16_leg_pool.csv has 66 rows and 0 Pettersson rows. The guard drops any normalized name shared by 2+ skaters on cached rosters, league-wide, in both build_pool and build_listed_pool.

## Residual gaps
1. The generator is unfixed (R-49 held), so every new nhl_<date>.json still merges same-name skaters. The other readers of the file have no guard:
   - research/dabble_tracking/builders/2026-12-16_dabble/select_new.py line 47 (PN = name-keyed load). Today's cands.json has Elias Pettersson points under at model_p 0.8552 vs no-vig 0.449 (gap +0.41) and over at 0.1448. It is not in slip 2026-12-16_dabble16_1101, because the sort averages model and no-vig, but nothing stops it next time.
   - scripts/grade_plan.py and scripts/leg_provenance_check.py read the same file with no collision check. Any calibration or grading that scores this entry scores the defenseman's forecast against the forward's result.
2. The guard fails open. nhl_duplicate_names() returns {} when no roster cache is readable, and the docstring says "noted by caller". Neither call site records that, so meta shows nothing and the guard is just off. The roster cache is thin: 8 files dated Dec 16 and 16 dated Dec 17. Teams without a recent file use their latest older roster.

## Money at stake
Low today: there are no tickets or slips with the leg. It recurs on every VAN game, and for any future same-name pair, until R-49 lands. The leg always looks like the biggest edge on the board, so any edge-ranked builder will pick it first.

## Concrete test
- Apply R-49 (key by athlete_id). Then assert len(players) == number of rostered skater ids for the slate teams on Dec 10-17. Today it should be off by one.
- Make nhl_duplicate_names() raise, or set meta['nhl_collision_guard']='INACTIVE', when no roster file is read. Test it by pointing ROOT at an empty rosters dir.
- Until R-49 lands, add the same duplicate-name skip to select_new.py and to grade_plan's NHL scoring.

Confidence: high on the facts, low on near-term dollars.

