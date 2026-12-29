# Sharp-consensus discount pockets against Kalshi
done_file: w3_d27_sharp_report.md

Priority: Blaine needs profitable 85%+ and 90%+ pregame Kalshi legs.

Find legs where synchronized, strictly pregame de-vigged sharp consensus (Pinnacle/Circa preferred) is 85%+ or 90%+ and exceeds the executable Kalshi ask by 3-4c, 4-5c, or 5-6c. Split by sport, market type, price band, and time to start. Match exact lines and sides; reject stale or later book quotes. Test whether the discount persists, and measure closing-line value plus realized ROI. Use /workspace/master-betting/research/runpod_gpu/batch19_build/data/ (kalshi_pregame_snapshots.parquet, sharp_event_odds.parquet, book_game_snapshots_dec.parquet) and /workspace/master-betting/research/freebuff_runs/sharp_legs.parquet. Report the exact discount threshold and filters, or the precise missing-data reason.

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

Write an interim report within 20 minutes and update it as results arrive, so a timeout does not lose the findings. Final report: /workspace/master-betting/research/freebuff_runs/w3_d27_sharp_report.md, with an identical copy at /workspace/master-betting/research/freebuff_runs/outputs/w3_d27_sharp_report.md. Start with the exact actionable rules and their out-of-sample ROI, or state plainly that none made money. Prefix helper files with w3_d27_sharp_.
