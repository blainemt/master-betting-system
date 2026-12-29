# Nov 13 Dabble 16 (daily best 16, all sports pooled) — BUILD ONLY, Blaine places
Built 11:07-11:15 AM PT. Fresh Dabble board 11:07 AM PT (scripts/dabble_board.py) + CBB/CFB board (board_extra.json) + final re-verify board 11:13 AM PT (board_final.json);
Kalshi prop mids + ESPN injuries 11:08 AM PT; ESPN scoreboards (all chosen games STATUS_SCHEDULED at 11:14 AM PT).
Model: production v3 pmf (nba/nhl_2026-11-13.json, Nov 12 9:15 PM PT) + cal_blend_v1 Platt (live=False -> speculative).
Pipeline: cands.py -> select16.py --excl (excl.json) -> nhl_check.py / nba_check.py (participation, recent stat lines) -> finalize.py -> write_slip.py.
Output: research/dabble_tracking/slips/2026-11-13_delivered16.{json,md}. Joint est 0.77% (independence, speculative).
Key choice: NHL Less 0.5 goals (Kalshi+Dabble ~87-95%) are the only 75%+ main-line legs; capped at 3/game, 2/team. Inferred shields ~0.5x on them (unverified).
