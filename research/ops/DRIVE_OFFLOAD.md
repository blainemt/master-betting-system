# Drive offload

Frees disk by staging cold files for Google Drive. The script never
uploads, never deletes originals, and never touches live services or
protected databases.

Destination folder (already created):

- [Master Betting - Cold archive](https://drive.google.com/drive/folders/1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk)
- Parent: `master-betting archive` (`1yH0v8_P1ng_gxw5zZOXsK0sRe8_4cve7`)

## When it runs

```bash
python3 research/ops/drive_offload.py status
python3 research/ops/drive_offload.py plan
python3 research/ops/drive_offload.py stage          # only if free disk < 30 GB
python3 research/ops/drive_offload.py stage --force  # stage anyway
```

`stage` packs files that have both mtime and ctime older than 7 days from:

- `data/raw` (except keep-trees below)
- research-round artifacts larger than 50 MB
- old logs under `data/logs` and `research/`

Chunks are `tar | zstd`, each under 95 MB (UploadFile's cap is 100 MB),
written to `data/ops/drive_offload_queue/<batch_id>/` with `MANIFEST.json`
and `*.members.jsonl`. A queue-level `PENDING.json` lists batches waiting
for an agent. Temp compressed output is kept under 3 GB per batch.

## What an agent must do

Scripts cannot call the Google Drive connector. A storage-compaction
agent (or any agent with Drive access) should:

1. Read `data/ops/drive_offload_queue/PENDING.json`.
2. Upload every `*.tar.zst.partNNN`, `MANIFEST.json`, and `*.members.jsonl`
   with `UploadFile`, connection `user-Google-drive`,
   `destination.folderId=1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk`.
3. Verify each Drive file's `size` from `get_file_metadata` equals the
   local byte size in the manifest.
4. Only after every size check passes, delete the listed local originals
   (re-hash first; skip any file that changed or is open) and then the
   staged chunks. Write `data/raw/ARCHIVED_TO_DRIVE.md` if raw files moved.
5. Mark the batch complete in `PENDING.json` (or remove it).

## Restore

From `/workspace/master-betting`:

```bash
cat ARCHIVE.tar.zst.part* > ARCHIVE.tar.zst
# confirm sha256 matches archives[].sha256 in MANIFEST.json
zstd -d -c ARCHIVE.tar.zst | tar -xf -
```

Paths inside the archives are repo-relative (`data/raw/...`).

## Never touched

- Live `data/master.db`, `data/snapshots.db`, `data/odds_hist.db` (and WAL/SHM)
- Any `*.box-store-snap-*` file
- The recorder, `stall_watchdog`, the `:8787` app, `forever2.sh` / its watchdog
- `models/` (in use)
- Git-tracked source code
- Files currently open by a process
- Locks, temp/partial files, and SQLite databases that still have a WAL/SHM sidecar
- Active raw trees: `gap_capture`, `nba_v2`, `nfl_v4`, `nhl_v2`, `grading`,
  `lineups`, `outside_models`, plus `nfl_games.csv`, `nfl_week_*.csv`, and
  the published NHL model/name files

Cold, closed `.db` files outside those trees (for example old research
dumps) may be staged. Live capture data under `data/raw/gap_capture` is
never staged.

## Mandatory keep-local checks

Every offload, including ad-hoc scripts and emergency fallback runs, must honor
/workspace/backups/run/OFFLOAD_EXCLUDE.txt (append only) and
research/backup_bot/RESTORED_KEEP_LOCAL.txt. Record every restored path in the
restored list before restoring it; these entries do not expire automatically.
New offload scripts should call research/ops/keep_local.py's keep_local_reason()
during selection and packing, and immediately before deleting each local file.
Before any manual or ad-hoc deletion, check the manifest:

    python3 -B /workspace/master-betting/research/ops/keep_local.py --manifest /path/to/manifest.json

A nonzero exit means do not bulk-delete: retain the listed files and recheck the rest.
