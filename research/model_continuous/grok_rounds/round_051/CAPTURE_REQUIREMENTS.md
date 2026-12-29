# L27: what a placement-time, slate-wide, pregame NHL points/assists capture would need
Written Dec 16 2026 ~4:30 AM PT, round 051. Read-only check. Nothing restarted, nothing fetched, no protected database opened.

## What exists today (quote-time log, research/model_continuous/quote_time_log)
- Snapshots every ~30 min, 311 files from Dec 3 to Dec 15 21:40 PT. The last NHL points rows are in the snapshot stamped Dec 14 00:30 UTC (Dec 13 16:30 PT).
- Logs both sides' bid/ask, minutes to tip, pregame flag, and series per market.
- NHL points (KXNHLPTS) rows stop after the Dec 13 afternoon snapshot. NHL assists (KXNHLAST) rows do not appear in any snapshot. The README notes NHL assists had 0 open pregame markets at its first snapshot, and assists are not in its logged prop list.
- The Dec 16 UTC snapshots hold NHL game, spread and total rows only.

## What a held-out score of the 2-game 50x proposal needs
1. Both NHL series: KXNHLPTS and KXNHLAST. The eligible pool uses both.
2. Slate-wide: every listed player/rung for every game on the slate, not only legs that appear on tracked tickets.
3. Pregame, placement-time: a snapshot shortly before each game's tip (the pool's asks are captured mostly within ~6 h or ~20–24 h before tip, depending on period). Record minutes to tip so the ask age can be matched to the in-sample pool.
4. Fields: ticker, series, player, team, event/game id, tip time, snapshot time, yes/no bid and ask, sizes, market status.
5. Coverage: at least 10 held-out slates with 6+ eligible games (Blindspots pass 158 suggestion).
6. Storage: plain files (parquet/csv) outside master.db, odds_hist.db, pm.db, snapshots.db and *.box-store-snap-*.
7. Settled results per leg, which already exist for Dec 15 in files outside the protected databases.
8. Scheduling is an operator decision. This note does not start, restart or change any process.
