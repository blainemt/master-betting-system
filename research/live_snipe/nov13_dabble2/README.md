# Nov 13 Dabble 2 slips (Blaine t1022u "And give me 2 dabble slips", 10:31 AM PT) — BUILD ONLY, Blaine places
Board: fresh public Dabble capture 2026-11-13 10:32 AM PT (prior latest was Nov 12 11:06 AM PT, ~23h stale -> refreshed).
Kalshi prop mids + ESPN injuries refetched 10:32-10:34 AM PT. Model: production v3 pmf (nba/nhl_2026-11-13.json, built Nov 12 9:15 PM PT) + cal_blend_v1 Platt.

STRICT RULES PRODUCE ZERO LEGS (select.py): no Dabble board leg has calibrated model >=75% with gap <8pt vs Dabble no-vig.
Dabble lists main lines (no-vig 50-70%); the only 75%+ market legs are NHL Less 0.5 goals/assists (no model pmf for goals/assists)
and Out players (Suggs). A 75% model leg on a ~55% main line violates the 8pt gap rule by construction.

FALLBACK (pool.py, select2.py): keep gap<8 vs Dabble no-vig AND Kalshi mid, model>=mkt-5, ESPN-injury clean, NBA proj min>=20
(More >=26), no PRA, no stars, no NHL Less 0.5 pts (<70%), and drop teams with NEW/uncertain absences not reflected in the
Nov 12 model file (IND, ORL, CLE, ATL, CHI, MEM, NO, HOU, SA, OKC). 6 legs each; each game on one slip; exhaustive game split.
Output slips.json, verify.json (backups + ESPN recent minutes). Kalshi overlap: all 11 games are on tonight's Kalshi plan (unavoidable).

# Two 16-leg slips (t1026u, built 3:12 PM PT) — BUILD ONLY, Blaine places
Board, ESPN injuries, and Kalshi mids refreshed 3:08 PM PT (scripts/dabble_board.py + fetch_aux.py + fetch.py; CBB/CFB in board_extra.json).
Output: slips16.json and slips16.md (select_slips16.py). Each slip is 10 model-backed NBA legs + 6 market-only NHL Less 0.5 goals (market 85%+).
4:00 PM PT games are on both slips and need to be placed immediately. Joints are independence products (speculative).
Davion Mitchell Less 2.5 threes was dropped on the refresh (model 11.5 pt above Dabble no-vig). MEM@NO skipped (Murray and others out today).
