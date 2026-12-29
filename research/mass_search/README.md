# research/mass_search — continuous mass edge search (paper only)

Read `LEADERBOARD.md` first. Rules are frozen in `PREREG.md` (commit 53029936, before the first pass).

- `build_data.py` → `data/k_legs.parquet` (Kalshi paper-trial legs joined to Kalshi settlements, pregame features only) and
  `data/g_lines.parquet` (NFL nflverse closing spreads/totals + untimed moneylines 2006–2026 with results).
- `search.py` → one pass: every 1–4-way cell over 17 Kalshi dims / 12 game-line dims, game-clustered one-sided t-tests on
  discovery rows, BH q=0.10 across the whole pass, then sealed validation/holdout + cluster bootstrap + slippage for BH
  passers only; 2 block-permutation null runs; descriptive parlay simulations with real joint outcomes.
- `publish.py` → `TEST_COUNTS.csv` (every pass, cumulative m), `registry.parquet/.csv`, `LEADERBOARD.md`,
  `survivors/MS-R<n>_SURVIVOR.md` (+ copy in `research/edge_lab/`, one-line alert appended to NEXT_FOCUS.md).
- `daemon.sh` → continuous loop (pid in `daemon.pid`, log `logs/daemon.log`): checks every 30 min, runs a pass when new
  graded paper-trial days land or every 24 h, nice 19 / ionice idle / 2 workers / 6 GB ulimit, skips if load > 7 or disk < 21 GB.
  Restart: `cd research/mass_search && nohup setsid ./daemon.sh >/dev/null 2>&1 &`. Stop: `kill $(cat daemon.pid)`.

Never places bets or changes promotion rules. A SURVIVOR is only a candidate for the existing forward OOS promotion rule.
