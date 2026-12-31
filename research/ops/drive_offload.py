#!/usr/bin/env python3
"""Stage cold files for Google Drive offload.

This script never uploads to Drive, never deletes originals, and never
touches protected live paths. It only builds tar.zst chunks (<95 MB) plus
a manifest in a queue folder when free disk is under 30 GB (or --force).

An agent with the Google Drive connector must then:
  1. Upload every chunk and the MANIFEST from the queue folder
  2. Verify each Drive file's size matches the local chunk
  3. Only then delete the offloaded originals and the staged chunks

See research/ops/DRIVE_OFFLOAD.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import importlib.util as _keep_importlib
_keep_spec = _keep_importlib.spec_from_file_location('backup_keep_local', '/workspace/master-betting/research/ops/keep_local.py')
_keep_module = _keep_importlib.module_from_spec(_keep_spec)
_keep_spec.loader.exec_module(_keep_module)
keep_local_reason = _keep_module.keep_local_reason

ROOT = Path("/workspace/master-betting")
QUEUE_ROOT = ROOT / "data" / "ops" / "drive_offload_queue"
DRIVE_PARENT_FOLDER_ID = "1yH0v8_P1ng_gxw5zZOXsK0sRe8_4cve7"
DRIVE_PARENT_NAME = "master-betting archive"
DRIVE_COLD_FOLDER_ID = "1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk"
DRIVE_COLD_FOLDER_NAME = "Master Betting - Cold archive"
DRIVE_COLD_FOLDER_LINK = "https://drive.google.com/drive/folders/1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk"

CHUNK_BYTES = 95_000_000  # under UploadFile's 100 MB cap
TEMP_BUDGET = 3_000_000_000
MIN_FREE_TO_SKIP = 30_000_000_000  # only stage when free disk is below this, unless --force
MIN_FREE_RESERVE = 8_000_000_000
LARGE_ARTIFACT_BYTES = 50 * 1024 * 1024
DEFAULT_AGE_DAYS = 7

BAD_SUFFIXES = (
    ".lock",
    ".sqlite3-shm",
    ".sqlite3-wal",
    ".db-wal",
    ".db-shm",
    "-wal",
    "-shm",
    "-journal",
    ".partial",
    ".tmp",
    ".temp",
)

SQLITE_SUFFIXES = (".db", ".sqlite", ".sqlite3")

# Active model / capture trees. Age alone is not enough to call these dispensable.
KEEP_RAW_TREES = (
    "cfb",  # active predictor panels and their immutable source caches
    "gap_capture",
    "nba_v2",
    "nba_box",
    "nfl_v2",
    "nhl_box",
    "games_v2",
    "nfl_v4",
    "nhl_v2",
    "grading",
    "lineups",
    "outside_models",
)

KEEP_RAW_FILES = {
    "nfl_games.csv",
    "nfl_week_2020.csv",
    "nfl_week_2021.csv",
    "nfl_week_2022.csv",
    "nfl_week_2023.csv",
    "nfl_week_2024.csv",
    "nfl_week_2025.csv",
    "nfl_week_2026.csv",
    "nhl_names.json",
    "nhl_baseline.published-model.json",
    "nhl_candidate.published-model.json",
    "nhl_development.published-results.json",
    "kalshi_http.lock",
    "ARCHIVED_TO_DRIVE.md",
}

PROTECTED_DBS = (
    ROOT / "data" / "master.db",
    ROOT / "data" / "snapshots.db",
    ROOT / "data" / "odds_hist.db",
)


def free_bytes(path: Path | None = None) -> int:
    st = os.statvfs(str(path or ROOT))
    return st.f_bavail * st.f_frsize


def iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def open_paths() -> set[str]:
    found: set[str] = set()
    proc = Path("/proc")
    for p in proc.iterdir():
        if not p.name.isdigit():
            continue
        fd_dir = p / "fd"
        try:
            for fd in fd_dir.iterdir():
                try:
                    found.add(os.readlink(fd))
                except OSError:
                    pass
        except OSError:
            pass
        for rel in ("cwd", "exe"):
            try:
                found.add(os.readlink(p / rel))
            except OSError:
                pass
    return found


def git_tracked() -> set[str]:
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "-z"], cwd=ROOT, stderr=subprocess.DEVNULL
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return set()
    return {os.fsdecode(x) for x in out.split(b"\0") if x}


def is_protected(path: Path, tracked: set[str], opened: set[str]) -> str | None:
    keep_reason = keep_local_reason(path)
    if keep_reason:
        return keep_reason
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    text = str(resolved)
    rel = None
    try:
        rel = str(path.relative_to(ROOT))
    except ValueError:
        pass

    name = path.name
    if ".box-store-snap-" in name:
        return "box-store-snap"
    if name.startswith("master.db") or name.startswith("snapshots.db") or name.startswith("odds_hist.db"):
        return "protected-db"

    for db in PROTECTED_DBS:
        try:
            if resolved == db.resolve() or text.startswith(str(db.resolve()) + "."):
                return "protected-db"
        except OSError:
            if path == db:
                return "protected-db"

    # Never touch live services / source.
    if rel:
        parts = Path(rel).parts
        if rel == "app.py" or rel.startswith("recorder/") or rel == "recorder":
            return "live-service"
        if rel in {
            "research/stall_watchdog.sh",
            "research/ops/watchdog.py",
        } or rel.endswith("/forever2.sh") or rel.endswith("/forever2_watchdog.sh"):
            return "live-service"
        if parts and parts[0] == "models":
            return "models-in-use"
        if rel in tracked:
            return "git-tracked"

    if text in opened or str(path) in opened:
        return "open-by-process"

    lower = name.lower()
    if lower.endswith(BAD_SUFFIXES) or lower.endswith(".swp"):
        return "lock-or-sqlite"
    if lower.endswith(SQLITE_SUFFIXES):
        for side in ("-wal", "-shm", "-journal"):
            if Path(str(path) + side).exists():
                return "sqlite-has-sidecar"
    return None


def in_keep_raw(path: Path) -> bool:
    try:
        rel = path.relative_to(ROOT / "data" / "raw")
    except ValueError:
        return False
    parts = rel.parts
    if not parts:
        return False
    if parts[0] in KEEP_RAW_TREES:
        return True
    if len(parts) == 1 and parts[0] in KEEP_RAW_FILES:
        return True
    return False


def skip_name(name: str) -> bool:
    if name in {".git", "__pycache__", ".venv", "node_modules"}:
        return True
    if name.endswith((".pyc", ".pyo")):
        return True
    return False


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def iter_raw_files(age_cutoff: float):
    raw = ROOT / "data" / "raw"
    if not raw.is_dir():
        return
    for dp, dns, fns in os.walk(raw):
        dns[:] = [d for d in dns if not skip_name(d)]
        for name in fns:
            if skip_name(name) or name == "ARCHIVED_TO_DRIVE.md":
                continue
            path = Path(dp) / name
            yield path, "data/raw", age_cutoff


def iter_research_artifacts(age_cutoff: float):
    research = ROOT / "research"
    if not research.is_dir():
        return
    for dp, dns, fns in os.walk(research):
        dns[:] = [d for d in dns if not skip_name(d)]
        for name in fns:
            if skip_name(name):
                continue
            path = Path(dp) / name
            try:
                size = path.lstat().st_size
            except OSError:
                continue
            if size < LARGE_ARTIFACT_BYTES:
                continue
            yield path, "research-artifact", age_cutoff


def iter_old_logs(age_cutoff: float):
    roots = [ROOT / "data" / "logs", ROOT / "research"]
    for base in roots:
        if not base.is_dir():
            continue
        for dp, dns, fns in os.walk(base):
            dns[:] = [d for d in dns if not skip_name(d)]
            for name in fns:
                if not (name.endswith(".log") or name.endswith(".log.gz") or name.endswith(".log.zst")):
                    continue
                yield Path(dp) / name, "old-log", age_cutoff


def collect_candidates(
    *,
    age_days: float,
    only_raw: bool,
    tracked: set[str],
    opened: set[str],
) -> tuple[list[dict], list[dict]]:
    cutoff = time.time() - age_days * 86400
    selected: list[dict] = []
    skipped: list[dict] = []

    generators = [iter_raw_files(cutoff)]
    if not only_raw:
        generators.append(iter_research_artifacts(cutoff))
        generators.append(iter_old_logs(cutoff))

    seen: set[str] = set()
    for gen in generators:
        for path, bucket, age_cut in gen:
            try:
                st = path.lstat()
            except OSError as exc:
                skipped.append({"path": str(path), "reason": f"stat-error:{exc}"})
                continue
            if not stat.S_ISREG(st.st_mode) or path.is_symlink():
                skipped.append({"path": str(path), "reason": "not-regular-file"})
                continue
            rel = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
            if rel in seen:
                continue
            seen.add(rel)

            reason = is_protected(path, tracked, opened)
            if reason:
                skipped.append({"path": rel, "reason": reason, "bucket": bucket})
                continue
            if bucket == "data/raw" and in_keep_raw(path):
                skipped.append({"path": rel, "reason": "keep-tree-live-model-or-capture", "bucket": bucket})
                continue
            if st.st_mtime > age_cut or st.st_ctime > age_cut:
                skipped.append({"path": rel, "reason": "too-recent", "bucket": bucket})
                continue
            selected.append(
                {
                    "path": rel,
                    "size": st.st_size,
                    "mtime": int(st.st_mtime),
                    "ctime": int(st.st_ctime),
                    "bucket": bucket,
                }
            )
    selected.sort(key=lambda r: r["path"])
    return selected, skipped


def group_key(rel: str) -> str:
    p = Path(rel)
    parts = p.parts
    if len(parts) >= 3 and parts[0] == "data" and parts[1] == "raw":
        return f"data_raw_{parts[2]}"
    if parts[0] == "research":
        return "research_artifacts"
    if len(parts) >= 2 and parts[0] == "data" and parts[1] == "logs":
        return "data_logs"
    return "misc"


def write_list(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            # tar --files-from treats lines as paths; never start with '-'
            if row["path"].startswith("-"):
                raise ValueError(f"unsafe tar path: {row['path']}")
            f.write(row["path"] + "\n")


def pack_group(name: str, rows: list[dict], outdir: Path) -> dict:
    """Stream tar | zstd into 95 MB parts. Hash members and parts. Keep temp under budget."""
    rows = [r for r in rows if not keep_local_reason(ROOT / r["path"])]
    orig_bytes = sum(r["size"] for r in rows)
    if free_bytes(outdir) - min(orig_bytes, TEMP_BUDGET) < MIN_FREE_RESERVE:
        raise SystemExit(
            f"refusing to pack {name}: free {free_bytes(outdir)/1e9:.1f} GB too low"
        )

    members = []
    for row in rows:
        path = ROOT / row["path"]
        digest = sha256_file(path)
        members.append(
            {
                "path": row["path"],
                "size": row["size"],
                "mtime": row["mtime"],
                "sha256": digest,
                "bucket": row["bucket"],
            }
        )

    listfile = outdir / f"{name}.files.txt"
    write_list(listfile, rows)

    prefix = name + ".tar.zst"
    parts_meta = []
    part_idx = 0
    current = None
    current_path = None
    current_size = 0
    current_hash = hashlib.sha256()
    total_hash = hashlib.sha256()
    written_total = 0

    def close_part():
        nonlocal current, current_path, current_size, current_hash, part_idx
        if current is None:
            return
        current.flush()
        os.fsync(current.fileno())
        current.close()
        parts_meta.append(
            {
                "name": current_path.name,
                "bytes": current_size,
                "sha256": current_hash.hexdigest(),
                "index": part_idx,
            }
        )
        current = None
        part_idx += 1

    def open_part():
        nonlocal current, current_path, current_size, current_hash
        current_path = outdir / f"{prefix}.part{part_idx:03d}"
        current = open(current_path, "wb")
        current_size = 0
        current_hash = hashlib.sha256()

    tar = subprocess.Popen(
        [
            "tar",
            "--format=posix",
            "--ignore-failed-read",
            "--no-recursion",
            "-C",
            str(ROOT),
            f"--files-from={listfile}",
            "-cf",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    zstd = subprocess.Popen(
        ["zstd", "-T0", "-3", "-q", "-c"],
        stdin=tar.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert tar.stdout is not None and zstd.stdout is not None
    tar.stdout.close()

    open_part()
    while True:
        buf = zstd.stdout.read(1 << 20)
        if not buf:
            break
        total_hash.update(buf)
        offset = 0
        while offset < len(buf):
            if current is None:
                open_part()
            take = min(len(buf) - offset, CHUNK_BYTES - current_size)
            piece = buf[offset : offset + take]
            current.write(piece)
            current_hash.update(piece)
            current_size += take
            written_total += take
            offset += take
            if current_size >= CHUNK_BYTES:
                close_part()
        if written_total > TEMP_BUDGET:
            # Should not happen for a single group under 3 GB compressed.
            close_part()
            zstd.kill()
            tar.kill()
            raise SystemExit(f"abort {name}: compressed output exceeded 3 GB temp budget")
    close_part()
    zstd_stdout_err = zstd.stderr.read() if zstd.stderr else b""
    tar_err = tar.stderr.read() if tar.stderr else b""
    z_rc = zstd.wait()
    t_rc = tar.wait()
    if t_rc not in (0, 1) or z_rc != 0 or not parts_meta:
        raise SystemExit(
            f"pack failed for {name}: tar_rc={t_rc} zstd_rc={z_rc} "
            f"tar_err={tar_err[-2000:]!r} zstd_err={zstd_stdout_err[-2000:]!r}"
        )

    return {
        "archive": prefix,
        "group": name,
        "orig_bytes": orig_bytes,
        "archive_bytes": written_total,
        "n_files": len(members),
        "sha256": total_hash.hexdigest(),
        "parts": parts_meta,
        "members": members,
        "tar_warnings": tar_err.decode("utf-8", "replace")[-2000:] if tar_err else "",
    }


def cmd_status() -> int:
    free = free_bytes()
    pending = []
    if (QUEUE_ROOT / "PENDING.json").exists():
        pending = json.loads((QUEUE_ROOT / "PENDING.json").read_text())
    print(
        json.dumps(
            {
                "free_bytes": free,
                "free_gb": round(free / 1e9, 2),
                "threshold_gb": 30,
                "would_stage": free < MIN_FREE_TO_SKIP,
                "pending_batches": pending,
                "drive_folder": DRIVE_COLD_FOLDER_LINK,
                "drive_folder_id": DRIVE_COLD_FOLDER_ID,
            },
            indent=2,
        )
    )
    return 0


def cmd_plan(args) -> int:
    tracked = git_tracked()
    opened = open_paths()
    selected, skipped = collect_candidates(
        age_days=args.min_age_days, only_raw=args.only_raw, tracked=tracked, opened=opened
    )
    by_group = defaultdict(lambda: {"n": 0, "bytes": 0})
    for row in selected:
        g = group_key(row["path"])
        by_group[g]["n"] += 1
        by_group[g]["bytes"] += row["size"]
    reasons = defaultdict(int)
    for row in skipped:
        reasons[row["reason"]] += 1
    print(
        json.dumps(
            {
                "free_gb": round(free_bytes() / 1e9, 2),
                "min_age_days": args.min_age_days,
                "selected_files": len(selected),
                "selected_bytes": sum(r["size"] for r in selected),
                "selected_gb": round(sum(r["size"] for r in selected) / 1e9, 3),
                "groups": {k: v for k, v in sorted(by_group.items())},
                "skipped_by_reason": dict(sorted(reasons.items())),
            },
            indent=2,
        )
    )
    return 0


def update_pending(batch: dict) -> None:
    QUEUE_ROOT.mkdir(parents=True, exist_ok=True)
    path = QUEUE_ROOT / "PENDING.json"
    items = []
    if path.exists():
        items = json.loads(path.read_text())
    items = [x for x in items if x.get("batch_id") != batch["batch_id"]]
    items.append(
        {
            "batch_id": batch["batch_id"],
            "created": batch["created"],
            "status": "pending_upload",
            "queue_dir": batch["queue_dir"],
            "manifest": batch["manifest_path"],
            "orig_bytes": batch["orig_bytes"],
            "archive_bytes": batch["archive_bytes"],
            "n_files": batch["n_files"],
            "n_parts": batch["n_parts"],
            "drive_folder_id": DRIVE_COLD_FOLDER_ID,
            "drive_folder_link": DRIVE_COLD_FOLDER_LINK,
            "note": (
                "Agent must upload every part and MANIFEST.json with UploadFile "
                "(connection user-Google-drive, destination.folderId="
                f"{DRIVE_COLD_FOLDER_ID}), verify Drive size == local size, "
                "then delete only the listed originals and staged chunks."
            ),
        }
    )
    path.write_text(json.dumps(items, indent=2) + "\n")


def cmd_stage(args) -> int:
    free = free_bytes()
    if free >= MIN_FREE_TO_SKIP and not args.force:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "skipped",
                    "reason": f"free disk {free/1e9:.1f} GB >= 30 GB; pass --force to stage anyway",
                },
                indent=2,
            )
        )
        return 0

    tracked = git_tracked()
    opened = open_paths()
    selected, skipped = collect_candidates(
        age_days=args.min_age_days, only_raw=args.only_raw, tracked=tracked, opened=opened
    )
    if not selected:
        print(json.dumps({"ok": True, "action": "nothing-to-stage", "skipped": len(skipped)}, indent=2))
        return 0

    batch_id = datetime.now().strftime("offload_%Y%m%dT%H%M%S")
    outdir = QUEUE_ROOT / batch_id
    outdir.mkdir(parents=True, exist_ok=False)

    groups = defaultdict(list)
    for row in selected:
        groups[group_key(row["path"])].append(row)

    # Merge tiny groups so we do not upload dozens of small archives.
    MISC = "data_raw_misc"
    MISC_LIMIT = 80_000_000
    if not args.no_merge_small:
        small = [k for k, rows in groups.items() if sum(r["size"] for r in rows) < MISC_LIMIT]
        if len(small) >= 2:
            for k in small:
                groups[MISC].extend(groups.pop(k))

    if args.groups:
        want = {g.strip() for g in args.groups.split(",") if g.strip()}
        groups = {k: v for k, v in groups.items() if k in want or any(k.startswith(w) for w in want)}
        if not groups:
            raise SystemExit(f"no matching groups among {want}")

    archives = []
    try:
        for name, rows in sorted(groups.items()):
            print(f"packing {name}: {len(rows)} files, {sum(r['size'] for r in rows)/1e6:.1f} MB", flush=True)
            meta = pack_group(name, rows, outdir)
            # drop member bodies to a sidecar so MANIFEST stays readable but complete
            members_path = outdir / f"{name}.members.jsonl"
            with open(members_path, "w", encoding="utf-8") as f:
                for m in meta["members"]:
                    f.write(json.dumps(m) + "\n")
            slim = dict(meta)
            slim["members_file"] = members_path.name
            slim["n_members"] = len(meta["members"])
            del slim["members"]
            archives.append(slim)
            # keep only current+previous compressed output under 3 GB by refusing next pack if needed
            staged = sum(p["bytes"] for a in archives for p in a["parts"])
            print(
                f"  -> {len(meta['parts'])} parts, {meta['archive_bytes']/1e6:.1f} MB compressed, running staged {staged/1e6:.1f} MB",
                flush=True,
            )
            if staged > TEMP_BUDGET:
                raise SystemExit(
                    f"staged compressed bytes {staged} exceeded 3 GB budget; "
                    "rerun after an agent uploads and removes earlier chunks"
                )
    except Exception:
        # leave partial queue for inspection; do not delete originals
        raise

    manifest = {
        "batch_id": batch_id,
        "created": iso_now(),
        "root": str(ROOT),
        "selection": {
            "min_age_days": args.min_age_days,
            "only_raw": args.only_raw,
            "keep_raw_trees": list(KEEP_RAW_TREES),
            "keep_raw_files": sorted(KEEP_RAW_FILES),
        },
        "drive": {
            "parent_folder": DRIVE_PARENT_NAME,
            "parent_folder_id": DRIVE_PARENT_FOLDER_ID,
            "folder": DRIVE_COLD_FOLDER_NAME,
            "folder_id": DRIVE_COLD_FOLDER_ID,
            "link": DRIVE_COLD_FOLDER_LINK,
        },
        "orig_bytes": sum(a["orig_bytes"] for a in archives),
        "archive_bytes": sum(a["archive_bytes"] for a in archives),
        "n_files": sum(a["n_files"] for a in archives),
        "n_parts": sum(len(a["parts"]) for a in archives),
        "archives": archives,
        "restore": {
            "steps": [
                f"Download every .tar.zst.partNNN and this MANIFEST into a working directory from {DRIVE_COLD_FOLDER_LINK}",
                "For each archive: cat ARCHIVE.tar.zst.part* > ARCHIVE.tar.zst",
                "Verify sha256 of the concatenated file matches archives[].sha256 in this MANIFEST",
                "From /workspace/master-betting: zstd -d -c ARCHIVE.tar.zst | tar -xf -",
                "Member sha256s are in the sidecar ARCHIVE.members.jsonl (uploaded with the batch)",
            ]
        },
        "agent_contract": {
            "upload": "Use cursor.box UploadFile, connection=user-Google-drive, destination.folderId="
            + DRIVE_COLD_FOLDER_ID
            + ". Chunks are already under 95 MB.",
            "verify": "get_file_metadata size must equal parts[].bytes for every part and for MANIFEST/members files.",
            "delete_local_originals": "Only after every size check passes. Re-hash each original and skip if changed or open.",
            "this_script_does_not_delete": True,
        },
    }
    reasons = defaultdict(int)
    for row in skipped:
        reasons[row["reason"]] += 1
    manifest["skipped_summary"] = dict(sorted(reasons.items()))

    manifest_path = outdir / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    batch = {
        "batch_id": batch_id,
        "created": manifest["created"],
        "queue_dir": str(outdir),
        "manifest_path": str(manifest_path),
        "orig_bytes": manifest["orig_bytes"],
        "archive_bytes": manifest["archive_bytes"],
        "n_files": manifest["n_files"],
        "n_parts": manifest["n_parts"],
    }
    update_pending(batch)
    print(json.dumps({"ok": True, "action": "staged", **batch, "groups": [a["group"] for a in archives]}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show free disk and pending offload batches")

    p_plan = sub.add_parser("plan", help="Print what would be staged (no writes)")
    p_plan.add_argument("--min-age-days", type=float, default=DEFAULT_AGE_DAYS)
    p_plan.add_argument("--only-raw", action="store_true")
    p_plan.add_argument("--force", action="store_true", help="unused for plan; accepted for symmetry")

    p_stage = sub.add_parser("stage", help="Pack cold files into the queue folder (no upload, no delete)")
    p_stage.add_argument("--min-age-days", type=float, default=DEFAULT_AGE_DAYS)
    p_stage.add_argument("--only-raw", action="store_true")
    p_stage.add_argument("--force", action="store_true", help="Stage even if free disk is above 30 GB")
    p_stage.add_argument("--groups", default="", help="Comma-separated group names to stage (after merge)")
    p_stage.add_argument("--no-merge-small", action="store_true", help="Do not fold groups under 80 MB into data_raw_misc")

    args = parser.parse_args()
    if args.cmd == "status":
        return cmd_status()
    if args.cmd == "plan":
        return cmd_plan(args)
    if args.cmd == "stage":
        return cmd_stage(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
