# Worker 5 — NFL pending helpers and status polish

Implemented offline explicit-stat NFL grading proposals, including receiving/rushing zeros. NFL real slips no longer use absence-based DNP inference. Snap-only participation never supplies a missing zero. Wrong-sport assists/goals remain unresolved.

Added read-only `python3 scripts/classify_nfl_pending.py`; optional `--quarantine` appends review flags only. No production database writes, grades, voids, orders, network requests, or pushes. Pending outcomes already exclude these rows from win/loss calibration; quarantine flags are review metadata rather than a global grader/calibration hook. See `research/grading/NFL_PENDING_APPLY.md` for limitations and apply requirements.

`/status` now displays audit classification counts and serves allowlisted evidence/apply documents through working local links. No unrelated home or sortable/filter changes were needed for this scope.

Validation: `SCHEDULER=0 python3 -m pytest -q tests/test_real_voids.py tests/test_status_page.py` — **22 passed**. Python compilation passed. Temporary SQLite tests verified default read-only behavior, preserved outcomes/existing flags, and idempotent optional quarantine. Other workers' unrelated working-tree changes were left intact.

## Dry run — local event 401873010

38 rows: 16 ungradable_missing_box_stat, 10 wrong_sport_market, 12 awaiting_source. **Zero proposed grades; all remain pending.**

| ID | Player | Classification | Proposed result |
|---|---|---|---|
| 46803 | Zavion Thomas | ungradable_missing_box_stat | pending |
| 46833 | Zavion Thomas | ungradable_missing_box_stat | pending |
| 46902 | Jaylon Johnson | wrong_sport_market | pending |
| 46970 | Austin Booker | wrong_sport_market | pending |
| 47020 | Roschon Johnson | ungradable_missing_box_stat | pending |
| 48193 | Mack Hollins | ungradable_missing_box_stat | pending |
| 48194 | Mack Hollins | ungradable_missing_box_stat | pending |
| 48195 | Romeo Doubs | ungradable_missing_box_stat | pending |
| 48276 | Jahdae Walker | ungradable_missing_box_stat | pending |
| 48308 | Sam Roush | ungradable_missing_box_stat | pending |
| 48344 | Jahdae Walker | ungradable_missing_box_stat | pending |
| 48346 | Cameron Latu | ungradable_missing_box_stat | pending |
| 48380 | Sam Roush | ungradable_missing_box_stat | pending |
| 48394 | Roschon Johnson | ungradable_missing_box_stat | pending |
| 48416 | Dillon Thieneman | wrong_sport_market | pending |
| 48429 | Cairo Santos | wrong_sport_market | pending |
| 48440 | Robert Spillane | wrong_sport_market | pending |
| 48442 | Jahdae Walker | ungradable_missing_box_stat | pending |
| 48481 | Christian Gonzalez | wrong_sport_market | pending |
| 48491 | Devin Bush | wrong_sport_market | pending |
| 48516 | Grady Jarrett | wrong_sport_market | pending |
| 48524 | Chicago Bears | awaiting_source | pending |
| 48535 | Andy Borregales | wrong_sport_market | pending |
| 48554 | Zavion Thomas | ungradable_missing_box_stat | pending |
| 48561 | New England Patriots | awaiting_source | pending |
| 48603 | Romeo Doubs | ungradable_missing_box_stat | pending |
| 48637 | James Lynch | wrong_sport_market | pending |
| 48676 | Tyson Bagent | ungradable_missing_box_stat | pending |
| 48685 | Caleb Williams & Drake Maye | awaiting_source | pending |
| 48692 | D'Andre Swift & Rhamondre Stevenson | awaiting_source | pending |
| 48699 | Drake Maye | awaiting_source | pending |
| 48700 | Caleb Williams | awaiting_source | pending |
| 48703 | A.J. Brown | awaiting_source | pending |
| 48704 | Luther Burden III | awaiting_source | pending |
| 48705 | Rome Odunze | awaiting_source | pending |
| 48706 | Colston Loveland | awaiting_source | pending |
| 48707 | D'Andre Swift | awaiting_source | pending |
| 48708 | Rhamondre Stevenson | awaiting_source | pending |

## Commit limitation

Local commit attempted but unavailable: `.git` is mounted read-only (`Unable to create .git/index.lock: Read-only file system`; object writes also rejected). Changes remain unstaged in the working tree. No push attempted. The concurrent High-confidence paper scan subsection in `docs/RUNBOOK.md` belongs to another worker and must not be included in this worker's isolated commit.
