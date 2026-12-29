# Pre-registration (written 2026-11-12 ~12:30 PT, before freeze and before any Nov 12 tip/outcome)
2nd-date replication of grok_work/nba_gamelines_fresh_2026-11-11 (Nov 11 result: fresh−stale LL CI −0.055..+0.021, FAIL; market best).
Same code (freeze.py with DAY=2026-11-12), same grade.py method (game-clustered mean LL, 5000 bootstrap, seed 0).
Primary: POOLED Nov 11 (10 games) + Nov 12 (4 games) game-level LL. Success iff fresh−stale CI upper < 0 AND fresh−market CI upper < 0.
Secondary (hygiene only): fresh−stale CI upper < 0 alone → supports applying the history-freshness fix to serving (still no edge claim).
Nov 12 alone reported but underpowered (4 games). No refits, no bets.
