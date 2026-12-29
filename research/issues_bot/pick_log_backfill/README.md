# pick_log result backfill for Dec 8 2026+ (sidecar) — Issues Bot, Dec 9 2026

## Problem
Results & Grading can't grade the Dec 8 picks because pick_log results in master.db stop at Dec 7 (PT game dates).
The :8787 app is down. Its daily `models.iterate.run_iteration` -> `grade_pending` -> `grade_pick_rows` is what
normally writes pick_log results. master.db is protected, so this backfill writes a sidecar instead.

## Sidecar
`data/pick_log_results_backfill_20261208plus.jsonl`: one line per graded pick. Fields:
`pick_log_id` (= pick_log.id), `result`, `actual`, `graded_at` (the pick_log result columns), plus
league, game_date_pt, event_id, home/away, venue, market, player, selection, line,
home_score, away_score, `score_source`, `box_source`, `box_sha256`, `box_url`, grader, real_entry.

`audit_ungraded.jsonl` (here): the Dec 8+ pending picks the production grader left ungraded, with a `reason`.

## How it was produced
`backfill_pick_log_sidecar.py --since 2026-12-08`
- Reads the cohort (pick_log rows with result IS NULL whose event starts on/after Dec 8 PT) from master.db via `mode=ro` + `query_only`.
- Calls the production `models.iterate.grade_pick_rows(app, rows, real_ids, now)` unchanged, so the grading rules are
  exactly the app's (ML/spread/total from events scores, props from the ESPN box via `app.box_stat`, Dabble DNP void, combos,
  real-entry and Kalshi-alt branches).
- `app.db` is replaced with a wrapper on a read-only connection. It captures each `UPDATE pick_log SET result=...` in memory
  and raises on any other write. `app.fetch` returns public ESPN JSON in memory and writes no receipts.
  Writes under data/raw/grading are suppressed.
- Scores: master.db `events` (home_score/away_score), the same table the grader reads. Each row is cross-checked against the
  cached ESPN final summary `data/raw/grading/espn_{lg}_{event}.json`, which the app uses for box stats.
- Validation: `--validate 2026-12-07` re-grades the 4,798 already-graded Dec 7 picks. All 4,798 match the stored result and actual.

Rerun (safe, read-only on master.db; rewrites only the sidecar and audit):
    cd /workspace/master-betting && nice -n 10 ionice -c2 -n7 python3 research/issues_bot/pick_log_backfill/backfill_pick_log_sidecar.py --since 2026-12-08

## Merging into pick_log once the app is back
Once :8787 is back, its own daily grading may fill these rows first. The merge only touches rows still NULL:
    python3 research/issues_bot/pick_log_backfill/merge_sidecar_into_pick_log.py            # dry run (read-only), shows counts
    python3 research/issues_bot/pick_log_backfill/merge_sidecar_into_pick_log.py --apply    # WRITES master.db: only after approval
--apply takes a SQLite online backup to data/backups_pre_x2/ first, then runs
`UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL` per sidecar row.
Dry run on Dec 9 10:2x AM PT: 4,950 would update, 0 already graded, 0 missing.

Readers (e.g. Results & Grading) can use the sidecar directly without merging: join on `pick_log_id` = `pick_log.id`,
and prefer pick_log.result when it is not NULL.

## Follow-up (Dec 9 2026, Grok Bot decision): settle the 324 ungraded props

`settle_ungraded_sidecar.py` reads `audit_ungraded.jsonl`, re-reads those picks from master.db read-only (only rows still
result IS NULL), and appends new rows to the sidecar. The earlier 4,950 sidecar lines are kept byte-for-byte.

1. **Name aliases** — `name_aliases.json` (pick name -> ESPN athlete id). Loaded in memory into
   `models.grade_evidence.ALIASES`; tracked source untouched. Then the production `grade_pick_rows` regrades them.
   Six aliases, all exact one-to-one last-name matches to a box athlete who played:
   Mitchell/Mitch Marner, Thomas/Tommy Novak, T. J./T.J. Hughes, Niklas/Nikke Kokko, Alex/Alexander Wennberg,
   Josh/Joshua Mahura. Result: 40 props regraded (8 win, 32 loss).
2. **Did not play** — still ungraded and not in the ESPN final box (after aliasing): sidecar `result="void"`,
   `void_reason` = `injured` (on the ESPN injury list in the same game summary; nickname-aware, e.g. Zachary/Zack Bolduc),
   `dnp` (listed in the box with didNotPlay), or `scratch` (in neither: healthy scratch / not dressed).
   `exclude_from_hit_rate=true`, `void_evidence` cites the ESPN status. Result: 284 void (injured 66, scratch 218, dnp 0).

Sidecar now: 5,274 rows = all Dec 8 pending picks (win 2,742 / loss 2,248 / void 284). `audit_ungraded.jsonl` is empty.
New sidecar fields: `settlement` (alias_regrade | void_did_not_play; absent on the original rows), `alias`,
`void_reason`, `void_evidence`, `exclude_from_hit_rate`.

Rerun (read-only on master.db): `python3 research/issues_bot/pick_log_backfill/settle_ungraded_sidecar.py`
It only processes audit rows not already in the sidecar, so rerunning it is a no-op once everything is settled.

Merge: the dry-run merge helper reports would-update counts by result, void reason and settlement. Voids go through the
same guarded `WHERE result IS NULL` update. pick_log has no void_reason column, so that stays sidecar-only.
