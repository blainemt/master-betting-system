# snapshots.db rollover — design (Codex Manager, Dec 8 2026 6:xx PM PT)

Status: **built and tested on synthetic fixtures only. Nothing was applied to, or written to, the live `data/snapshots.db`.**
Running `--apply` / `--install-gate --apply` on the live DB needs Blaine's explicit words; recorder-side changes
(`patches/rollover_support.patch`) are NOT applied.

Files: `rollover.py` (tool) · `patches/rollover_support.patch` (recorder trigger gate + reader helper; `git apply --check` passes) ·
`tests/` (46 pytest tests, synthetic DBs built from the real schema) · `estimates/*.json` (read-only live dry-runs) · this file.

## 1. What the "history_freshness window" really is

`models/history_freshness.py:recorder_finals(..., since='2026-10-01')` and `history_freshness_nhl.py` (same default) read
`raw_blob` (ESPN scoreboard) from `since` onward. That constant is a *lower bound on what is read*, not a retention window, and it
predates the first recorded row (**2026-10-21 11:09 UTC**), so **no row is currently outside it**. The cutoff therefore has to be
a rollover parameter (`--cutoff 14d` recommended). Consequences:

* `raw_blob` (read in full by history_freshness for finals, serving path) and `line_snapshot` (read in full by
  `pick_tracking`) are **not** in the default table set. Default = `kalshi_ladder_snapshot, news_lag, kalshi_offer_page`
  (~79% of all bytes). `news_lag` is write-only in live code. Ladders are read by event/ticker and `fetched_at <= decision time`,
  i.e. recent data, except CLV look-backs (`recorder/kalshi_alt_review.close_for`).
* Anything else can be added with `--tables ...` / `--tables all`; the reader helper makes that safe locally.

## 2. Mechanism

```
rollover.py --src data/snapshots.db --cutoff 14d --archive data/snapshots_archive/seg01.db   # dry-run (default): read-only plan
rollover.py ... --copy-only --max-bytes 2000000000 --seal        # copy + verify a segment; src stays read-only
rollover.py ... --apply --max-bytes 2000000000 --seal            # copy + verify + delete from src (needs the gate)
rollover.py --src ... --install-gate --apply                     # one-time trigger migration (or apply the recorder patch)
rollover.py --src ... --vacuum-plan                              # numbers only, never vacuums
rollover.py --src ... --archive seg01.db --restore [--apply]     # rollback
```

Per table the moved set is the **maximal id-prefix whose rows all have `ts < cutoff`** (`id` is dense and append-only; boundary found
by binary search on the table's own timestamp column; the copy loop stops at the first row that is not `< cutoff`, so a late-stamped
row can never drag newer rows into the archive). The newest row of every table always stays (an emptied table would let SQLite hand
out archived ids again; `INTEGER PRIMARY KEY` has no AUTOINCREMENT).

Batch loop (`--batch` rows, capped by `--batch-bytes`, default 5000 rows / 48 MiB):

1. read the batch from `--src` (read-only connection);
2. `INSERT OR IGNORE` into the archive (same `CREATE TABLE`/`CREATE INDEX` text as the source incl. UNIQUE `payload_hash`, CHECKs; plus
   strict append-only triggers — the archive is immutable too), commit with `synchronous=FULL`;
3. **verify**: re-read the archive rows for that id range; row count and a canonical type-tagged SHA-256 must equal what the source
   returned, else exit 3 and nothing is deleted;
4. write the manifest (`<archive>.manifest.json`) **before** deleting, so readers and crash recovery always know where rows went;
5. only with `--apply`: delete in transactions of `--delete-chunk` (500) rows, `--pause-ms` (250) apart, each `BEGIN IMMEDIATE`, with
   `rows deleted == expected` asserted or the chunk is rolled back; PASSIVE WAL checkpoint every `--checkpoint-chunks` (10) chunks,
   waiting while the un-checkpointed backlog exceeds `--max-wal-bytes` (256 MiB); `journal_size_limit` 256 MiB on the tool's own
   connection. Stops cleanly (exit 5) if free disk < `--min-free-bytes` (2 GiB) or a reader pins the WAL.

Resume is idempotent (re-copy is `INSERT OR IGNORE`, verify re-runs, deletes only touch verified ids). `--seal` finalises the segment:
exact per-table `rows`, `lo_id/hi_id`, `content_sha256` (batching-independent), `journal_mode=DELETE`, `file_sha256`/`file_bytes` for
Backup Bot's upload check. A sealed segment is never extended; the next run uses a new `--archive`.

## 3. Triggers (the part that must not be fought)

`recorder/storage.py:connect()` runs, for every history table and at **every** recorder connect,
`CREATE TRIGGER IF NOT EXISTS immutable_<t>_DELETE BEFORE DELETE ... RAISE(ABORT,'append only')` (and the same for UPDATE).
There is no maintenance flag, so a plain `DELETE` of old rows always aborts, and dropping the trigger would be reverted on the next
connect (and is exactly what Backup Bot declined to do at 6:04 PM). The legitimate design:

* **Gate-aware DELETE trigger** (same name, so the recorder's `IF NOT EXISTS` stays a no-op, including *old* recorder code that is
  already running):
  `BEFORE DELETE ON t WHEN NOT EXISTS (SELECT 1 FROM rollover_gate g WHERE g.tbl='t' AND OLD.id BETWEEN g.lo_id AND g.hi_id) BEGIN SELECT RAISE(ABORT,'append only'); END`
* The tool inserts the gate row for exactly the verified id range, deletes that range, deletes the gate row and commits **in one
  transaction**. Other connections only ever see committed state, so the gate is **never visible/open to the recorder or anyone else**;
  a crash or error rolls the whole chunk back. Tests prove: the gate is invisible outside its transaction, opens only for its
  table+range, a second connection cannot use it, and every other `DELETE`/`UPDATE` still aborts with `append only`.
* **UPDATE triggers are never touched.** Strictness for everything outside an open gate is unchanged.
* The tool **refuses `--apply` (exit 4)** while a table still has the legacy strict trigger, and prints how to install the gate:
  (a) apply the patch — `storage.connect()` then creates the gated trigger for new DBs and atomically migrates legacy ones
  (`BEGIN IMMEDIATE`, drop+create per table, re-checked under the write lock, idempotent, unknown trigger SQL left alone); needs the
  recorder to reconnect/restart, i.e. Blaine's words; or (b) `rollover.py --install-gate --apply`: the same migration in one short
  DDL transaction, no recorder restart (old recorder code does not revert it). Either one is a live-DB write ⇒ Blaine's words.
* Tables whose DELETE trigger is missing are deleted without a gate; unrecognised trigger SQL (`other`) is refused.

## 4. Readers

`models/snapshot_archive.py` (new, in the patch): `connect_ro(db=None, since=None, allow_missing=False)` is a drop-in for
`sqlite3.connect('file:...?mode=ro', uri=True)`. With manifests present it ATTACHes the needed segments read-only and creates a **TEMP
VIEW with the original table name** (temp wins name resolution) = archive segments `UNION ALL` main, so `SELECT * FROM line_snapshot`
etc. work unchanged. Correctness rules, each driven by a review finding and covered by a test:

* a copied-but-not-yet-deleted batch, or a restored one, is never counted twice (segments overlapping `min(main.id)` use `NOT EXISTS`
  on the PK; segments below it are read as-is; overlapping segments are trimmed by id range);
* columns are projected by name (a segment sealed before a column was added reads as NULL there);
* **loud, never silently truncated**: unreadable manifest, a needed segment that is not on local disk (offloaded to Drive), or > 9
  needed segments raise `ArchiveError`/`ArchiveMissingError` naming the file and its Drive location, unless `allow_missing=True`
  (then a `RuntimeWarning` says history is incomplete). `since=` skips segments whose newest row is older than the window.
* Patched call sites (all read-only): `history_freshness.recorder_finals` and `history_freshness_nhl.recorder_finals` (strict:
  serving path), `pick_tracking` quote load and `kalshi_alt_review.close_for` (`allow_missing=True`: analytics degrade with a warning rather
  than crash the daily run).
* **Not patched** (they take a connection from callers, query only recent windows, or are placement/other-owner code): `engine/placeable.py`,
  `engine/news_opp.py`, `gap_scan.py`, `alt50.py`, `models/lab/kalshi_ladders.py`, `recorder/kalshi_alt_paper.py`,
  `models/accuracy/audit.py` (inventory counts will shrink), `scripts/daily_*`, ~100 `research/**` scripts. Anything that needs ladders
  older than the cutoff must switch to `snapshot_archive.connect_ro(...)` (one-line change). Bet Placer owns `placeable.py`.

## 5. Disk math (estimates from read-only point reads on the live DB at Dec 9 02:4x UTC; `estimates/`)

Method: `mode=ro` URI; `PRAGMA page_count/freelist_count/auto_vacuum`; per-table `min/max(id)`, binary search for the cutoff id on the
timestamp column, ~300-600 evenly spread point reads of `length()` per table (no scans, no `dbstat`, no `count(*)` over the big
tables; ids are dense, so row counts are id spans), a 4 KiB page-packing model plus index key sizes. **Calibration:** model total
for *all* rows of all 12 tables = 43.9 GB vs actual file 42.63 GB (+3%).

Live DB: 42.63 GB (`page_size 4096`, `page_count 10,404,382`), **`auto_vacuum=NONE`, `freelist_count=0`**, WAL 0.85 GB (high-water mark).
Data span 2026-10-21 → now (49 days). Disk (`df /`): 3.3–4.8 GB free (the platform's ~17 GB `master.db.box-store-snap` copy comes
and goes; Backup Bot quotes 20 GB with it absent). Plan for the worst case.

| default tables, cutoff | rows moved | payload | **archive file (local, transient)** | freed inside snapshots.db |
|---|---|---|---|---|
| 7 d  (Dec 2) | 8.41 M | 18.5 GB | **27.9 GB** | same |
| **14 d (Nov 25)** | **6.36 M** (ladder 3.667 M, news_lag 2.676 M, offer_page 13.6 k) | **13.8 GB** | **20.7 GB** (15.9 + 3.95 + 0.84) | ≈ 20.7 GB |
| 21 d (Nov 18) | 5.42 M | 11.5 GB | 17.2 GB | |
| 30 d (Nov 9)  | 2.12 M | 4.3 GB | 6.5 GB | |

Ladder rows are 2.7 KB, i.e. one per 4 KiB page, so file cost ≈ 1.5× payload. Adding `line_snapshot` (14 d: 3.78 M rows, 1.5 GB) and
`raw_blob` (14 d: 47 k rows, 3.7 GB) would move another 5.2 GB. Live estimates for all five tables are in `estimates/dryrun_live_*.json`.

**Three facts that shape the run plan**

1. **The source file does not shrink.** With `auto_vacuum=NONE` deleted pages go to the freelist; `incremental_vacuum` is a no-op
   (`--vacuum-plan`: reclaim 0 B today; after a 14 d rollover it would report ≈ 20 GB on the freelist but still 0 B reclaimable by
   `incremental_vacuum`). What the rollover buys is a **growth holiday**: new rows reuse the freelist, so `snapshots.db` stops growing.
   Recent ingest ≈ 0.6 GB/day (24–27 MB/h last 2 days; ≈ 1.0 GB/day averaged over the last 7 d), so 20.7 GB lasts ≈ **20–35 days**.
2. **The archive has to fit on disk while it is built.** 20.7 GB ≫ 3–5 GB free, so the tool works in **segments**: `--max-bytes 2000000000`
   (archive *file* size, overshoot ≤ one batch) ⇒ ~10 segments for 14 d. Peak extra local disk = 1 segment (2 GB) + WAL backlog (≤ 0.3 GB;
   measured: deleting a row of a table with 2 indexes writes ~11.9 KB of WAL, so 500-row chunks ≈ 6 MB). Backup Bot uploads each sealed
   segment, verifies `file_sha256`, and removes the local `.db` (keeps the tiny manifest, sets `"drive"` in it) before the next segment starts.
3. **Shrinking the file needs a one-off ≈ live-size of free space.** After a 14 d rollover live content ≈ 22 GB. `VACUUM INTO`/`VACUUM`
   would reclaim ≈ 20 GB but needs ≈ 22 GB free and stops writers; not possible at 3–5 GB free. Option (not run, not scripted): once Backup has
   ≥ 25 GB free, pause the recorder (Blaine's words), `VACUUM INTO` a new file with `auto_vacuum=INCREMENTAL` set first, swap, restart. After
   that `incremental_vacuum` works and future rollovers return space immediately.

## 6. Run plan (live DB; steps 2+ need Blaine's explicit words)

0. Pre-checks (read-only, safe any time): `rollover.py --src data/snapshots.db --cutoff 14d` (dry-run) and `--vacuum-plan`; Backup Bot confirms
   Drive folder + ≥ 3 GB free; no heavy job running (the tool is I/O-heavy: ≈ 44 GB of WAL traffic for 14 d, throttled by `--pause-ms`).
1. Review/accept the patch (or choose option (b) below). Optionally apply only the reader half first — it is inert without manifests.
2. Install the gate: (a) apply the patch + recorder reconnect, or (b) `rollover.py --src data/snapshots.db --install-gate --apply --tables all`.
3. Loop, one segment per iteration (tool exits 0 when nothing is left older than the cutoff):
   `rollover.py --src data/snapshots.db --apply --cutoff 14d --archive data/snapshots_archive/seg$(date +%m%d_%H%M).db --max-bytes 2000000000 --seal`
   (use the *same* `--cutoff` timestamp for all iterations — pass an absolute ISO time, not `14d`, so the boundary does not drift);
   then Backup Bot: upload `.db` + `.manifest.json`, verify sha256 against `file_sha256`, delete local `.db`.
   Optional safer variant per segment: `--copy-only` first (src untouched, fully verified), then `--apply` into the *same unsealed* archive.
4. Afterwards: `PRAGMA wal_checkpoint(TRUNCATE)` in a quiet moment, `--vacuum-plan` to record the freelist, add a weekly run with a rolling
   absolute cutoff (the same command) to keep the hot window at 14 d.
5. Monitor: `snapshots.db` size flat; `freelist_count` falls as rows arrive; recorder log has no `database is locked`.

Checks the operator can run at any time: `rollover.py --src ... --cutoff <same>` shows remaining rows; manifests list every segment with `rows`,
`content_sha256`, `drive`.

## 7. Rollback

* Every moved row is in a verified, immutable, checksummed segment; the manifest is written before the first delete. Nothing is lost if the tool
  dies at any point (tested by a simulated crash between delete chunks: readers still see all rows).
* Undo one or all segments: `rollover.py --src data/snapshots.db --archive segNN.db --restore --apply` (inserts only — the append-only triggers
  allow inserts; ids preserved; per-batch checksum verify; manifest renamed `.restored`). Segments that were offloaded are downloaded first.
  Restoring needs ≈ segment size of free space *inside* the freelist, so it cannot fail for lack of disk as long as the freelist from the rollover
  is still unused; partially restoring keeps the other segments visible (tested).
* Gate: `DROP TRIGGER` + recreate the legacy strict trigger (text in `rollover.legacy_trigger_sql`) restores the exact pre-change schema; the
  `rollover_gate` table is empty and harmless.
* Readers: reverting the reader half of the patch is safe at any time; without manifests `connect_ro` is a plain read-only connect.

## 8. Independent review (Codex, read-only) and what changed

Codex flagged 9 issues; all fixed and tested: manifest published only after delete (now before); an emptied table could reuse archived ids (newest row
always stays); overlapping segments double counted and a partial restore hid other segments (NOT EXISTS / range trim in the view); cutoff could
sweep in newer rows (copy stops at the first row `>= cutoff`); reader silently dropped segments beyond the attach limit (now raises); unreadable
manifests ignored (now raises); resume corrupted the running chain (replaced by an exact sealed `content_sha256`); `SELECT *` broke on schema drift
(named columns).

## 9. Known limits / open items

* Not run on live: gate install, any copy, any delete. Real-world throughput (WAL checkpointing on a 42 GB DB with a constantly-writing recorder)
  is untested; the tool is built to stop cleanly (exit 5) rather than push through.
* `max 9` local segments can be attached to one connection; keep segments ≥ 2–3 GB and offloaded ones off disk (they raise if needed).
* Reader coverage is partial (§4). Restoring a segment from Drive for a research read = copy `.db`+`.manifest.json` into `data/snapshots_archive/`.
* `line_snapshot`/`raw_blob` can be rolled later; both feed live code paths (`pick_tracking`, history_freshness) that must keep their archive local.
* The `immutable_*_UPDATE` triggers and the `payload_hash UNIQUE` semantics are unchanged; `rollover_gate` is the only new table.
