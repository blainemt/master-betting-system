# CLA-795 scripts: walk-forward of the CLA-745 in-play rules, pass 3

Run everything (about 30 s):

```
PYTHONDONTWRITEBYTECODE=1 python3 /workspace/master-betting/research/claude_architect/reports/CLA-795_scripts/run_all.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s /workspace/master-betting/research/claude_architect/reports/CLA-795_scripts -p "test_cl795.py"
```

**Data rules.** No SQLite database, `-wal`/`-shm` file, parquet or box-store snapshot was opened. Inputs are gzipped JSONL grade files and earlier report extracts. `research/live_game/forward/dec27_2026-12-27/` was not read, so the Dec 27+ holdout stays sealed.

| File | What |
|---|---|
| `s1_market_grid.py` → `grid795.jsonl` | NBA in-game Kalshi spread and total rungs, Dec 11–26 PT slates, 111 games. The source is the 5-minute wall-clock grid from scheduled tip, priced from the last completed 1-minute candle (`research/live_game/forward/*/…rows_spread_total.jsonl.gz`, ladder_2026-12-15 through dec26). YES and NO asks are paired, giving `mid` and `w` (width). Only rows with ask in [0.80, 0.995) are kept: 92,701 rows, 23 MB |
| `s2_market_walkforward.py` → `s2_results.json` | Period table by window, minute bin, class, ask band and width. Walk-forward (expanding by date) of ask, mid, ask − h_window and mid − h_window, plus a learned early-window veto |
| `s4_placed_walkforward.py` → `s4_results.json` | `CLA-704_scripts/u704.jsonl` placed legs. Strict walk-forward of the learned veto window; game-matched market control (P2); lane × window tables (P3); in-play move against the pregame mid (P4); out-of-sample ticket factor on `CLA-671_scripts/panel671.jsonl` (P5) |
| `s5_game_shock.py` → `s5_results.json` | The 9 NBA games holding placed 0–20 min legs ("E9"): placed pregame legs there, the market by window there, and the other 102 games |
| `cl795.py`, `test_cl795.py` | Game-clustered cell, paired Brier and window helpers, with 3 tests (pass) |
| `p2_print.py`, `p4_print.py`, `*_digest*.txt` | Text digests the report tables were copied from |
| `multiple_testing_ledger.jsonl` | 12 primary looks plus a summary of the descriptive ones |

**Conventions**
- Universe for the market tables: side ask in [0.85, 0.99), taking the first observation per (ticker, side, window).
- Windows: wall-clock minutes from grid start, in {0–20, 20–60, 60+}.
- Residual = hit − ask, in percentage points. SE is clustered by game.

**Check values**
- Market 0–20 min: n 3,595, 111 games, −0.79 pp (SE 1.05).
- Placed walk-forward reproduces CLA-745: 470 forward legs, 35 games, ask Brier 0.13697.
- Placed NBA 0–20 min: raw −7.66 (98 legs, 9 games). The market in the same games and window ran −8.41. Net of that, +0.75 (SE 5.17).

**Side effect to note:** running the CLA-745 tests (`python3 -m unittest … CLA-745_scripts`) created `CLA-745_scripts/__pycache__/` at 11:20 PT on Dec 28. Removing it was refused in this session. It is bytecode only and safe to delete.
