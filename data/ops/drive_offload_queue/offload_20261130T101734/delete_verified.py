#!/usr/bin/env python3
"""Delete local originals only after Drive size verification and a sha256 recheck.

This is a one-shot helper for a single staged batch. It never talks to Drive.
It refuses protected live paths, open files, git-tracked files, changed hashes,
and anything outside the repo root. Staged tar.zst parts are removed only if
every original in the batch was deleted. MANIFEST.json and *.members.jsonl stay.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BATCH_DIR = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
MANIFEST_PATH = BATCH_DIR / "MANIFEST.json"
PENDING_PATH = ROOT / "data" / "ops" / "drive_offload_queue" / "PENDING.json"

PROTECTED_NAMES = (
    "master.db",
    "snapshots.db",
    "odds_hist.db",
    "pm.db",
)


def load_offload():
    path = ROOT / "research" / "ops" / "drive_offload.py"
    spec = importlib.util.spec_from_file_location("drive_offload", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def prefix_of(rel: str) -> str:
    parts = Path(rel).parts
    if rel.startswith("data/raw/"):
        if len(parts) >= 3:
            return "/".join(parts[:3])
        return rel
    if len(parts) >= 2:
        return "/".join(parts[:2])
    return rel


def extra_protected(path: Path, rel: str) -> str | None:
    name = path.name
    if ".box-store-snap-" in name:
        return "box-store-snap"
    for db in PROTECTED_NAMES:
        if name == db or name.startswith(db + ".") or name.startswith(db + "-"):
            return "protected-db"
    lowered = rel.lower()
    if rel == "app.py" or rel.startswith("recorder/") or "/forever2" in lowered:
        return "live-service"
    if "stall_watchdog" in lowered or rel.endswith("forever2.sh") or rel.endswith("forever2_watchdog.sh"):
        return "live-service"
    if Path(rel).parts and Path(rel).parts[0] == "models":
        return "models-in-use"
    return None


def load_members(manifest: dict) -> list[dict]:
    rows = []
    for archive in manifest["archives"]:
        members_file = BATCH_DIR / archive["members_file"]
        with members_file.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                row["_archive"] = archive["group"]
                rows.append(row)
    return rows


def classify(mod, members, tracked, opened):
    results = []
    for row in members:
        rel = row["path"]
        item = {
            "path": rel,
            "size": row["size"],
            "sha256": row["sha256"],
            "archive": row["_archive"],
            "action": "skip",
            "reason": None,
        }
        if rel.startswith("/") or ".." in Path(rel).parts:
            item["reason"] = "unsafe-path"
            results.append(item)
            continue
        path = (ROOT / rel)
        try:
            if path.resolve().is_relative_to(ROOT.resolve()) is False:
                item["reason"] = "outside-root"
                results.append(item)
                continue
        except (OSError, ValueError):
            item["reason"] = "unresolvable"
            results.append(item)
            continue

        try:
            st = path.lstat()
        except FileNotFoundError:
            item["reason"] = "missing"
            results.append(item)
            continue
        except OSError as exc:
            item["reason"] = f"stat-error:{exc}"
            results.append(item)
            continue

        if stat.S_ISLNK(st.st_mode):
            item["reason"] = "symlink"
            results.append(item)
            continue
        if not stat.S_ISREG(st.st_mode):
            item["reason"] = "not-regular-file"
            results.append(item)
            continue

        reason = extra_protected(path, rel) or mod.is_protected(path, tracked, opened)
        if reason:
            item["reason"] = reason
            results.append(item)
            continue
        if mod.in_keep_raw(path):
            item["reason"] = "keep-tree-live-model-or-capture"
            results.append(item)
            continue
        if st.st_size != row["size"]:
            item["reason"] = "size-changed"
            results.append(item)
            continue
        digest = mod.sha256_file(path)
        if digest != row["sha256"]:
            item["reason"] = "hash-changed"
            results.append(item)
            continue
        item["action"] = "delete"
        results.append(item)
    return results


def update_pending(batch_id: str, patch: dict) -> None:
    items = json.loads(PENDING_PATH.read_text())
    found = False
    for item in items:
        if item.get("batch_id") == batch_id:
            item.update(patch)
            found = True
            break
    if not found:
        raise SystemExit(f"batch {batch_id} not found in PENDING.json")
    PENDING_PATH.write_text(json.dumps(items, indent=2) + "\n")


def main() -> int:
    apply = "--apply" in sys.argv
    mod = load_offload()
    manifest = json.loads(MANIFEST_PATH.read_text())
    members = load_members(manifest)
    if len(members) != manifest["n_files"]:
        raise SystemExit(
            f"member count {len(members)} != manifest n_files {manifest['n_files']}"
        )

    tracked = mod.git_tracked()
    opened = mod.open_paths()
    results = classify(mod, members, tracked, opened)
    to_delete = [r for r in results if r["action"] == "delete"]
    skipped = [r for r in results if r["action"] != "delete"]
    deleted_bytes = sum(r["size"] for r in to_delete)
    prefix_files = defaultdict(int)
    prefix_bytes = defaultdict(int)
    for row in to_delete:
        key = prefix_of(row["path"])
        prefix_files[key] += 1
        prefix_bytes[key] += row["size"]

    report = {
        "batch_id": manifest["batch_id"],
        "apply": apply,
        "n_files": manifest["n_files"],
        "classified_delete": len(to_delete),
        "classified_delete_bytes": deleted_bytes,
        "skipped": skipped,
        "prefix_files": dict(sorted(prefix_files.items())),
        "prefix_bytes": dict(sorted(prefix_bytes.items())),
    }
    if not apply:
        print(json.dumps(report, indent=2))
        return 0 if not skipped else 2

    deleted = 0
    deleted_bytes_actual = 0
    skip_during_delete = list(skipped)
    for row in to_delete:
        path = ROOT / row["path"]
        # Recheck open set and hash immediately before unlink.
        opened_now = mod.open_paths()
        reason = extra_protected(path, row["path"]) or mod.is_protected(
            path, tracked, opened_now
        )
        if reason:
            skip_during_delete.append({**row, "action": "skip", "reason": "recheck-" + reason})
            continue
        if path.lstat().st_size != row["size"]:
            skip_during_delete.append({**row, "action": "skip", "reason": "recheck-size-changed"})
            continue
        if mod.sha256_file(path) != row["sha256"]:
            skip_during_delete.append({**row, "action": "skip", "reason": "recheck-hash-changed"})
            continue
        os.unlink(path)
        deleted += 1
        deleted_bytes_actual += row["size"]

    chunk_deleted = []
    if deleted == manifest["n_files"] and not skip_during_delete:
        for archive in manifest["archives"]:
            for part in archive["parts"]:
                part_path = BATCH_DIR / part["name"]
                if part_path.exists():
                    if part_path.stat().st_size != part["bytes"]:
                        raise SystemExit(f"staged chunk size mismatch before delete: {part['name']}")
                    os.unlink(part_path)
                    chunk_deleted.append(part["name"])
    else:
        report["chunks_kept"] = "some originals were skipped; staged chunks left in place"

    receipt = {
        "batch_id": manifest["batch_id"],
        "deleted": deleted,
        "deleted_bytes": deleted_bytes_actual,
        "skipped": skip_during_delete,
        "prefix_files": dict(sorted(prefix_files.items())) if not skip_during_delete else None,
        "prefix_bytes": dict(sorted(prefix_bytes.items())) if not skip_during_delete else None,
        "n_files": manifest["n_files"],
        "orig_bytes": manifest["orig_bytes"],
        "archive_bytes": manifest["archive_bytes"],
        "n_parts": manifest["n_parts"],
        "manifest_drive_id": "1OlmBoGKaAuJxYXRyNDjcRaa3FeCcM8FZ",
        "folder_id": "1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk",
        "drive_file_ids": {
            "data_raw_game_lines_capture.tar.zst.part000": "1n-hAIBxPMY-yNBADiXClunQAo2I5DD_2",
            "data_raw_misc.tar.zst.part000": "1yZMZ2tsqgJ61DjwM8_tev2v367jYAdHD",
            "research_artifacts.tar.zst.part000": "1OUBZR0i-sd09A_mndyixB3eUzDNNu7A-",
            "data_raw_game_lines_capture.members.jsonl": "17qY6sZ4SdJ0kDFsahh_l1ilXv-vBbscG",
            "data_raw_misc.members.jsonl": "17by8cNM42DZ1rdoURJdnoJZpd63D7Pcf",
            "research_artifacts.members.jsonl": "1JZfpaYLk0z9BHcHm3yRG2Zg_b1PKVIar",
            "MANIFEST.json": "1OlmBoGKaAuJxYXRyNDjcRaa3FeCcM8FZ",
        },
        "chunks_deleted": chunk_deleted,
        "completed": iso_now(),
    }
    if skip_during_delete:
        # Keep accurate prefixes only for files actually deleted.
        pf = defaultdict(int)
        pb = defaultdict(int)
        skipped_paths = {s["path"] for s in skip_during_delete}
        for row in to_delete:
            if row["path"] in skipped_paths:
                continue
            key = prefix_of(row["path"])
            pf[key] += 1
            pb[key] += row["size"]
        receipt["prefix_files"] = dict(sorted(pf.items()))
        receipt["prefix_bytes"] = dict(sorted(pb.items()))

    (BATCH_DIR / "DELETE_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    patch = {
        "status": (
            "completed_uploaded_verified_deleted"
            if deleted == manifest["n_files"] and not skip_during_delete
            else "uploaded_verified_partial_delete"
        ),
        "completed": receipt["completed"],
        "manifest_drive_id": receipt["manifest_drive_id"],
        "drive_file_ids": receipt["drive_file_ids"],
        "verification": (
            "all Drive sizes matched local; "
            f"{deleted} originals deleted after sha256 recheck"
            + (f"; {len(skip_during_delete)} skipped" if skip_during_delete else "")
        ),
        "deleted_originals": deleted,
        "deleted_bytes": deleted_bytes_actual,
        "skipped": len(skip_during_delete),
    }
    update_pending(manifest["batch_id"], patch)
    print(json.dumps(receipt, indent=2))
    return 0 if not skip_during_delete and deleted == manifest["n_files"] else 2


if __name__ == "__main__":
    sys.exit(main())
