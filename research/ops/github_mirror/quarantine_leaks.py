#!/usr/bin/env python3
"""Remove secret-scan findings from the sanitized mirror only; never touch the source."""
import json, os, sys
from pathlib import Path

def quarantine(repo, report):
    root = Path(repo).resolve()
    findings = json.loads(Path(report).read_text())
    if not isinstance(findings, list) or not findings:
        raise ValueError("invalid or empty findings report")
    paths = set()
    for f in findings:
        raw = f.get("File") if isinstance(f, dict) else None
        if not raw:
            raise ValueError("finding has no file")
        p = Path(raw)
        if not p.is_absolute():
            p = root / p
        p = Path(os.path.abspath(p))
        rel = p.relative_to(root)
        if not rel.parts or rel.parts[0] == ".git":
            raise ValueError("finding outside mirror content")
        if p.is_symlink() or not p.is_file() or p.resolve() != p:
            raise ValueError("unexpected finding path")
        if rel.parts[0] == "db_snapshots":
            raise ValueError("finding in database snapshot; manual review required")
        paths.add(p)
    if len(paths) > 100:
        raise ValueError("too many flagged files; aborting")
    for p in sorted(paths):
        p.unlink()
        print("withheld from mirror:", p.relative_to(root))
    if any(p.exists() for p in paths):
        raise ValueError("flagged file remains")
    return len(paths)

if __name__ == "__main__":
    try:
        n = quarantine(sys.argv[1], sys.argv[2])
        print(f"withheld {n} flagged files; source files unchanged")
    except Exception as e:
        print(f"quarantine failed: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
