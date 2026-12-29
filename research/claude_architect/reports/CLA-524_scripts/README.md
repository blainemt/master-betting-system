# CLA-524 scripts (cross-sport transfer: pregame projected PP1 unit changes)

Built 2026-12-28 00:34–01:15 PT with inline `jq` only (read-only inputs, no SQLite, outcomes through Dec 25). Report: `../cla-524_cross_sport_transfer_pregame_projected_pp1_unit_changes.md`.

| File | Command shape | Notes |
|---|---|---|
| `nba_asof524.jsonl` | `jq -s -c '<group by team, sort games by date, per player: s, sl, pl, b5, a5, m5, p5, nch, dg>' ../CLA-067_scripts/pg.jsonl` | Keeps players with minutes > 0 in final games |
| `nba_legs524.jsonl` | `cat nba_asof524.jsonl ../CLA-504_scripts/nba_legs_rank504.jsonl \| jq -s -c '<join on g + name; classes cL, cE; ok flag>'` | `ok` = 5 earlier team games, previous ≤ 4 days ago, ≥ 3 appearances |
| `nba_vac524.jsonl` | `jq -s -c '<per team-game: base starters with ≥ 4 of prior 5 starts; vac = base not playing tonight>' nba_asof524.jsonl` | "Did not play" stands in for the OUT list (optimistic) |
| `res_nba_box.json` | clean-sample carry rates and minute/point deltas | §3.1.1 |
| `res_nba_class.json` | `def agg` = n, hit, ask, hit−ask, date-clustered SE, hit−cp, halves split at Dec 15 | §3.1.2–3.1.3 |
| `res_nba_wf.json` | per-date reduce; cell offset = sum(hit−ask)/(n+50) from earlier dates; clip [0.01, 0.99]; test dates ≥ Dec 8 | §3.1.7 |
| `res_nfl_snap.json` | `cat snap_counts_2024.csv snap_counts_2025.csv \| jq -R -s` (REG, RB/WR/TE, 4 consecutive earlier weeks) | §3.3 |
| `rw/rw_2026-12-03.html` | CLA-243 `inflate_gz.jq` with `row` removed and the member body ending `$o[:-1] \| implode`, run with `jq -s -r` | Rotowire page holds 3 games of starter cards (`lineups-viz__title` STARTERS / BENCH / MAY NOT PLAY / OUT, names in `lineups-viz__player-name` spans) |

Printed but not saved: the vacancy × side × role table (§3.1.4) and the `E_PROMO` YES drill (§3.1.5). Both are a single `cat nba_vac524.jsonl nba_legs524.jsonl | jq -s` pass (or a filter on `nba_legs524.jsonl` for the drill).

Runner notes: a grep pattern containing a less-than sign was refused; write it in jq as `<` inside a regex string instead.
