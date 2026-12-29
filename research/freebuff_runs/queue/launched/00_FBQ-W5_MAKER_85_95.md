# Zero-fee pregame maker fill EV on 85-95c legs
done_file: w5_d27_maker_report.md

Priority: Blaine needs profitable 85%+ and 90%+ pregame Kalshi legs.

Test resting pregame limit orders on 85-90c and 90-95c Kalshi legs. Start from /workspace/master-betting/research/claude_architect/C2_STEP2_FROZEN_SPEC.md and /workspace/master-betting/research/freebuff_runs/c2_step2_resting_limit.py, c2_step2_resting_limit_run.log, and _c2_step2_trades_cache.jsonl. Verify maker fees by series rather than assuming every series is zero-fee. Compare joining the bid, improving the bid by 1c without crossing, and taker entry. Use conservative queue-aware fills (trade-through), cancel before game start, and measure fill rate, adverse selection, markouts, and realized settlement EV per posted order and per fill. Split by sport, dominant/underdog side, and time to start.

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

Write an interim report within 20 minutes and update it as results arrive, so a timeout does not lose the findings. Final report: /workspace/master-betting/research/freebuff_runs/w5_d27_maker_report.md, with an identical copy at /workspace/master-betting/research/freebuff_runs/outputs/w5_d27_maker_report.md. Start with the exact actionable rules and their out-of-sample ROI, or state plainly that none made money. Prefix helper files with w5_d27_maker_.
