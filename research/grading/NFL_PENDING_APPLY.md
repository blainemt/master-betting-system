# NFL pending apply plan

Scope: the 38 IDs in NFL_PENDING_2026-10-23.md, event 401873010. Read-only local ESPN evidence; no network, Odds API, orders, or missing-stat voids.

Run `python3 scripts/classify_nfl_pending.py` for a JSON dry run. Current evidence yields 16 ungradable_missing_box_stat, 10 wrong_sport_market, 12 awaiting_source, and **zero proposed grades**. All 38 remain pending.

`models.real_voids.nfl_pending_decision` supports explicit receiving REC/YDS/TGTS, rushing YDS, and passing YDS, including numeric zero. It requires a completed event, exact normalized single-player match, supported category, finite statistic and line, and over/under selection. Conflicting values, absent athletes, absent categories, dash placeholders, ambiguous fantasy/team points, combined players, generic assists/goals, and snap counts without the requested statistic remain pending. Participation is not evidence of a zero. NFL real-slip grading now bypasses the basketball absence/DNP heuristic.

The script does not apply proposed grades. To apply a future proposal, first verify event identity, immutable local box snapshot/hash, exact source market semantics, and the current pending row. Use the normal settlement entry point only where the helper is wired (real slips); other ledger rows require a separately reviewed, guarded update. Never mass-void this cohort.

## Optional quarantine flags

`python3 scripts/classify_nfl_pending.py --quarantine` appends `wrong_sport_market` and `quarantine:wrong_sport_market` to the ten still-pending wrong-market rows. It validates league/event identity, preserves all prior flags, is transactional and idempotent, and changes no result, actual, grade timestamp, or probability. No deletion. Default mode opens SQLite read-only.

Calibration currently selects win/loss rows; these pending rows are already excluded. Flags make their quarantine explicit for review/export, but are not a universal exclusion hook in all graders. Do not manually settle these aliases or include them in calibration until original market semantics are resolved. No quarantine write was applied to the live database by this task; the optional path was verified against a temporary database.

The status page links to both this plan and the original classification through its read-only document viewer.
