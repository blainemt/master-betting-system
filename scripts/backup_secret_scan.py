#!/usr/bin/env python3
"""Scan a tree for credential-like material that must not be uploaded.

PEM hits require a real key block (BEGIN + base64 body + END), not just a
header string in docs or source that wraps a key from the environment.
Binary files are skipped (NUL in the first 8 KiB), matching grep -I.

usage: backup_secret_scan.py ROOT [--out FILE] [--skip-db]
Exit 0 if clean, 5 if hits were written, 2 on usage error.
"""
import argparse, os, re, sys

# Real PEM block: header, substantial base64 body, footer.
PEM_BLOCK = re.compile(
    br"-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/=\r\n]{64,}-----END [A-Z ]*PRIVATE KEY-----"
)
# OpenAI-style sk- tokens and KEY = "...." assignments with a long literal.
OTHER = re.compile(
    br"(sk-[A-Za-z0-9]{20,}|(API|SECRET|PRIVATE)_?KEY *[=:] *['\"][A-Za-z0-9/+]{16,})"
)

SKIP_DIR_NAMES = {"__pycache__", ".pytest_cache", "venv", ".venv", "node_modules", "logs", "screenshots"}

def skip_dir(rel):
    parts = rel.split("/")
    if parts[0] == ".git" or rel == "data/raw" or rel.startswith("data/raw/"):
        return True
    if "cache" in rel.lower() or ".firecrawl" in parts or any(p in SKIP_DIR_NAMES for p in parts):
        return True
    return False

def skip_file(rel, name, skip_db):
    if name.endswith((".log", ".lock", ".pid", ".whl", ".pyc", ".bundle")):
        return True
    if skip_db and name.endswith((".db", ".sqlite", ".sqlite3")):
        return True
    if name.endswith(("-wal", "-shm", "-journal")):
        return True
    if ".bak-" in name or ".box-store-snap-" in name or name.endswith(".before.sqlite"):
        return True
    if name == "config.env" or name.endswith(".env") or name.startswith(".env"):
        return True
    low = name.lower()
    if "secret" in low or "credential" in low or "token" in low:
        return True
    if name.endswith((".pem", ".key")) or name.startswith("id_rsa"):
        return True
    return False

def is_binary(sample):
    return b"\x00" in sample

def scan_file(fp):
    try:
        if not os.access(fp, os.R_OK):
            return False
        with open(fp, "rb") as f:
            sample = f.read(8192)
            if is_binary(sample):
                return False
            data = sample + f.read()
    except OSError:
        return False
    return bool(PEM_BLOCK.search(data) or OTHER.search(data))

def walk(root, skip_db):
    hits = []
    for dirpath, dirs, files in os.walk(root, topdown=True, followlinks=False):
        rel_root = os.path.relpath(dirpath, root)
        if rel_root == ".":
            rel_root = ""
        keep = []
        for d in dirs:
            rel = d if not rel_root else rel_root + "/" + d
            if not skip_dir(rel):
                keep.append(d)
        dirs[:] = keep
        for name in files:
            rel = name if not rel_root else rel_root + "/" + name
            if skip_file(rel, name, skip_db):
                continue
            if scan_file(os.path.join(dirpath, name)):
                hits.append(rel)
    return hits

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out")
    ap.add_argument("--skip-db", action="store_true")
    args = ap.parse_args()
    hits = walk(args.root, args.skip_db)
    if args.out:
        with open(args.out, "a" if os.path.exists(args.out) and os.path.getsize(args.out) else "w") as f:
            if hits:
                f.write("\n".join(hits) + "\n")
    for h in hits:
        print(h)
    if hits:
        print(f"secret_hits={len(hits)}", file=sys.stderr)
        return 5
    print("secret_hits=0", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
