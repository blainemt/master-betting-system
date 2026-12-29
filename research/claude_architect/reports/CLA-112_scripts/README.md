# CLA-112 helper files

Every number in the CLA-112 report was computed with inline `jq` on the files below (Python and DuckDB were denied in the research runner). No SQLite database was opened. `cla112_settlement_audit.py` is a prototype that has **not been executed**; run `python3 cla112_settlement_audit.py --selftest` first and expect `PASS`.

## Files

| File | Rows | Content |
|---|---:|---|
| `slip_legs.jsonl` | 1,833 | One row per leg from every `research/dabble_tracking/slips/*.json` (80 rows come from files with no `slip_id`) |
| `box_nba.jsonl` | 5,682 | ESPN player rows from `research/dabble_tracking/evidence/nba_*.json` and `boxes/nba_*.json` (150 games); includes `dnp`, `nstats`, `min`, start `utc`, `done` |
| `box_nhl.jsonl` | 6,599 | ESPN skater and goalie rows from `evidence/nhl_*.json` and `boxes/nhl_*.json` (140 games); `s` is shots on goal, `so` is shootout goals |
| `nhlapi_dec.jsonl` | 4,032 | League API skater rows from `builders/2026-12-16_dabble/nhl_box_new` and `builders/2026-12-08_dabble/nhl_box_new` (111 games, Dec 1 to Dec 15) |
| `ev_games.jsonl` | 294 | One row per evidence file: event id, UTC start, completed flag, scores |
| `regrade.jsonl` | 1,833 | `slip_legs.jsonl` plus the independent grade: `my` (win, loss, void_dnp, not_in_box, no_box, no_ev_no_match, period_1q), `myv` (stat), `how` (ev or date join), `bev`, `bmin`, `butc` |
| `cla112_settlement_audit.py` | | Prototype shadow auditor (report section 8) |

Reused from `../CLA-088_scripts/`: `legs_all.jsonl` (ledger grades by source), `legs_u.jsonl` (962 graded unique legs with probabilities), `t_boxnov_nhl.jsonl` and `t_box1217_nhl.jsonl` (league API skater rows), `t_boxnov_nba.jsonl` and `t_boxnov2_nba.jsonl` (later NBA box snapshots).

## Row fields in `slip_legs.jsonl`

`slip, date, cohort, size, nlegs, mode, placed, xg (exclude_from_grading), sup (superseded), i, player, team, lg, stat, mkt, raw, line, main_line, side, period, ev, start, dstart, game, pe (p_est), pm (model_p), q (market no-vig), mult, dec`.

## Method by report section

| Section | Input | Method |
|---|---|---|
| 3 | `regrade.jsonl` + `CLA-088_scripts/legs_all.jsonl` (sources `csv`, `led1216`) | Join on slip, player, normalised stat, line, side; compare result and stat value |
| 4.1 | `slip_legs.jsonl` | Count lines equal to their floor |
| 4.2 | `regrade.jsonl`, `data/raw/nba_box/40191006{6,7}.json`, `data/raw/nba_v2/summary/401909894.json` | Legs graded `void_dnp` or `not_in_box`; name search in the later boxes |
| 4.3 | `box_nhl.jsonl` + three league API files; `box_nba.jsonl` + two later NBA snapshots | Join skaters on Eastern date, team (`LA` to `LAK`, `TB` to `TBL`, `NJ` to `NJD`, `SJ` to `SJS`, `UTAH` to `UTA`), first initial, surname; keep one-to-one matches; regrade each leg on the second source |
| 4.4 | `slip_legs.jsonl` rows with `main_line`, `legs_all.jsonl` source `box1217` | Grade the same actual on `line` and on `main_line` |
| 4.5 | `regrade.jsonl` | Pacific date of the box start against the slip date; slip start minus box start in minutes |
| 5.1 | `regrade.jsonl`, `research/dabble_tracking/results_ledger.csv`, `research/live_tracker/dabble_entries.json`, `data/dabble_payouts.json` | Wins and losses per entered slip; payout under the scaled and the unscaled table |
| 6 | `CLA-088_scripts/legs_u.jsonl` | Hit rate, mean probability and Brier by chronological block and by market band; block E1 recomputed with the one flipped label |

## Name and date rules used in every join

- Name key: lowercase, accents folded (`ü` to `u`, `è` and `é` to `e`, and so on), letters only, trailing `jr`, `sr`, `ii`, `iii`, `iv` removed. Without the accent fold, four ledger legs (Tim Stützle three times, Alexis Lafrenière once) fail to match.
- Pacific date: UTC start minus 7 hours before 2026-11-01 09:00 UTC, minus 8 hours after.
- A leg is a win for Less when actual < line and for More when actual > line; equal is a push. No slip line was a whole number.

## Runner notes

The programs are single-line `jq -s` calls; this runner rejects multi-line programs, comment lines and `jq -f`. `jq` errors with "explode input must be a string" when `ascii_downcase` meets a null player (16 slip legs have no player), so wrap names with `(. // "")`.
