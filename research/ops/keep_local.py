#!/usr/bin/env python3
"""Shared keep-local rules for every Drive offload, including pre-delete checks."""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys

ROOT = "/workspace/master-betting"
EXCLUDE = "/workspace/backups/run/OFFLOAD_EXCLUDE.txt"
RESTORED = ROOT + "/research/backup_bot/RESTORED_KEEP_LOCAL.txt"

# These remain protected even if the box-local exclusion file is unavailable.
ALWAYS_KEEP = (
    "research/nhl/cos050_cos051_2026-12-22/",
    "research/matchup_features/cos095b_impact/",
    "research/matchup_features/cos100_paid_feeds/",
    EXCLUDE,
    RESTORED,
    ROOT + "/research/ops/keep_local.py",
)

_cache = {}


def absolute(path) -> str:
    p = os.fsdecode(os.fspath(path))
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    return os.path.normpath(p)


def _load(filename, required=False):
    try:
        st = os.stat(filename)
    except FileNotFoundError:
        if required:
            raise RuntimeError(f"Required offload exclusion list is missing: {filename}")
        return set(), ()
    key = (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    cached = _cache.get(filename)
    if cached and cached[0] == key:
        return cached[1]
    exact = set()
    globs = []
    with open(filename, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = absolute(line)
            exact.add(p)
            if any(c in line for c in "*?["):
                globs.append(p[:-3] + "/*" if p.endswith("/**") else p)
    result = (exact, tuple(globs))
    _cache[filename] = (key, result)
    return result


def _matches(p, rules):
    exact, globs = rules
    cur = p
    while True:
        if cur in exact:
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return any(fnmatch.fnmatchcase(p, g) for g in globs)


_ALWAYS = ({absolute(p) for p in ALWAYS_KEEP}, ())


def keep_local_reason(path) -> str | None:
    """Return a reason to retain a file. Restored entries do not expire automatically."""
    p = absolute(path)
    candidates = {p, os.path.realpath(p)}
    lists = (
        ("keep-local", _ALWAYS),
        ("keep-local", _load(EXCLUDE, required=True)),
        ("restored-keep-local", _load(RESTORED, required=True)),
    )
    for reason, rules in lists:
        if any(_matches(c, rules) for c in candidates):
            return reason
    return None


def main():
    ap = argparse.ArgumentParser(
        description="Check paths before offloading or deleting. Exit 1 if any path must be kept."
    )
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--manifest", help="JSON manifest containing members with path or rel")
    ap.add_argument("--stdin", action="store_true", help="Read newline-separated paths from stdin")
    args = ap.parse_args()
    paths = list(args.paths)
    if args.manifest:
        with open(args.manifest, encoding="utf-8") as f:
            data = json.load(f)
        base = data.get("base_dir", ROOT)
        for m in data["members"]:
            p = m.get("path", m.get("rel"))
            if p is None:
                raise ValueError("Manifest member has no path")
            paths.append(p if os.path.isabs(p) else os.path.join(base, p))
    if args.stdin:
        paths.extend(line.rstrip("\n") for line in sys.stdin if line.strip())
    if not paths and not args.manifest and not args.stdin:
        ap.error("provide paths, --manifest, or --stdin")
    kept = []
    for p in paths:
        reason = keep_local_reason(p)
        if reason:
            kept.append({"path": p, "reason": reason})
    print(json.dumps({"checked": len(paths), "keep_local": kept}, indent=2))
    return 1 if kept else 0


if __name__ == "__main__":
    raise SystemExit(main())
