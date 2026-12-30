# Fleet backlog refill: cross-book lead-lag (ALL)

Test whether sharp-book moves lead Kalshi prices on game lines using only pre-tip snapshots.

Focus sport: ALL.
Also check near-miss lines and their inverse side.

Rules: research only. Never place orders or bets. Never open data/master.db, data/pm.db, data/snapshots.db or any -wal/-shm file. Do not edit live model code (game_model.py, picks.py). Do not git push. Use only data dated <= 2026-12-26 for fitting; count every tested variant in the multiple-testing ledger; report calibration, leakage checks and out-of-sample results.

Queued by fleet_supervisor.py at 2026-12-29 06:14:21 PT because the lane queue fell below its floor.
