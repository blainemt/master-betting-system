# Role-locked player floors with close-spread Q4 safety
done_file: w2_d27_floors_report.md

Priority: Blaine needs profitable 85%+ and 90%+ pregame Kalshi legs.

Test NBA PTS/REB/AST/3PT/PRA YES floors, NFL rushing/receiving/passing YES floors, and NHL SOG/points YES floors at 85-90c and 90-95c. Use only lagged pregame role evidence: starter status, prior minutes/snaps/ice time stability, usage, and distance between the floor and prior distribution. Compare games with close pregame spreads (NBA <=3, <=6, <=9; NFL <=3, <=7) versus mismatches, to test Q4/garbage-time benching. NHL: filter on pregame confirmed goalie and ice time.
Replicate the post-hoc candidate from outputs/win_on_85_95_legs.md (KXNBAREB YES, line 3.5-4.5, ask >0.85 and <=0.90) on other seasons/data and adjacent lines, and report whether it survives. Compare protected versus regular settlement only where actual protected prices and settlement rules exist.

## Common method
- Read /workspace/master-betting/research/freebuff_runs/outputs/win_on_85_95_legs.md first and build on it. Other inputs: /workspace/master-betting/research/runpod_gpu/batch19_build/data/. Use all available past seasons where relevant.
- Core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis, or UFC.
- Predeclare a small set of variants. Use walk-forward chronological evaluation, deduplicate repeated snapshots, and report n, games, dates, hit rate, average price, ROI after actual Kalshi fees, game/date-clustered t-stats, and Benjamini-Hochberg correction. Also evaluate 3/5/8/12-leg cross-game tickets after the empirical RFQ haircut.
- ROI claims require real executable Kalshi prices. Label any sportsbook or proxy results separately. Do not claim an edge without positive out-of-sample ROI.
- Log every tested variant in the existing multiple-testing ledger (experiment_log.jsonl / multiple_testing_ledger.csv).
- Offload heavy compute to Agent37 (see /workspace/master-betting/research/agent37_fleet/README.md). Keep local memory under 512 MB and use one thread.
- Research only: no bets, no live code or model changes, no external messages, no git push. Winners go only to a proposed paper test.

## Strict guardrails
- NEVER touch master.db, pm.db, snapshots.db, any -wal/-shm files, :8787, or live production models. Do not recursively scan data/.
- The only allowed database is /workspace/master-betting/data/odds_hist.db, opened with sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True) and PRAGMA query_only = ON.
- Hard date cutoff: max_date <= 2026-12-26 for every game, quote, feature and outcome. Filter before reading outcomes. Never open Dec 27+ results or the Dec 28-Feb 25 holdout.
- Never print secrets.

Write an interim report within 20 minutes and update it as results arrive, so a timeout does not lose the findings. Final report: /workspace/master-betting/research/freebuff_runs/w2_d27_floors_report.md, with an identical copy at /workspace/master-betting/research/freebuff_runs/outputs/w2_d27_floors_report.md. Start with the exact actionable rules and their out-of-sample ROI, or state plainly that none made money. Prefix helper files with w2_d27_floors_.
