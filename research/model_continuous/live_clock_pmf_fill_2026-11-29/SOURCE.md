# PBP source addendum (does not rewrite the frozen SPEC)

The frozen SPEC still says to use `data/raw/nba_v2/summary/<gid>.json`. That path is still preferred.

Grok Bot ordered a paper-only fill of the 103 `missing_raw_summary` games, using only custodied period+clock PBP that already exists, without inventing PBP, PMFs, or asks. If `nba_v2/summary/<gid>.json` is absent, this run uses `data/raw/grading/espn_nba_<gid>.json` when that file already exists. Those files are gitignored under `data/raw/` and were already on disk (mtime 2026-11-06 18:49 PT through 2026-11-29 07:29 PT, all before this fill). They are ESPN summary JSON with the same `plays` / `boxscore` / `header` shape. On the previously scored games, play sequence, period, clock, and participant athlete ids matched the v2 summary on 26 of 27 games; the other game differed in one play's text only, not in period/clock/participants.

No other rule changes. Same rungs, k, snapshots, p_ignore, p_clock, remaining/48, PBP-vs-box reconcile, positive-minute box condition, clock-order drop, custody, n_ask rule, bootstrap seed. Do not copy grading files into `nba_v2/summary`. If a game still has no file at either path, it stays `missing_raw_summary`.
