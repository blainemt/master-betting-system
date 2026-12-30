#!/usr/bin/env python3
"""Lean sanitized export of /workspace/master-betting into the GitHub mirror checkout.

Includes: all code, docs, configs, bet ledgers, research reports/result summaries,
and small curated data (json/jsonl/csv/tsv <= 128 KiB).
Excludes: databases (handled as LFS snapshots), bulk raw data (data/raw), binary
bulk (parquet/pkl/npz/gz/...), caches, venvs, vendored libs, secrets, bank and
withdrawal records, and protected files (game_model.py, picks.py) which are never
opened. Never follows symlinks. Writes export_lean_report.json next to the checkout.
"""
import os, shutil, stat, sys, json, fnmatch
from pathlib import Path

SRC = Path("/workspace/master-betting")
DST = Path(os.environ.get("MIRROR_DIR", "/home/box/master-betting-mirror/repo"))
REPORT = Path(os.environ.get("MIRROR_REPORT", str(DST.parent / "export_lean_report.json")))
MAX = 50 * 1024 * 1024
SMALL_DATA = 128 * 1024

CODE_EXT = {".py", ".md", ".sh", ".bash", ".yaml", ".yml", ".toml", ".cfg", ".ini", ".sql",
            ".html", ".css", ".js", ".ts", ".rst", ".pyx", ".patch", ".service", ".example",
            ".txt", ".svg", ".mmd", ".r", ".ipynb"}
DATA_EXT = {".json", ".jsonl", ".csv", ".tsv", ".ndjson"}
LEDGER_PREFIXES = ("data/real_bets/", "data_pack_for_review/")
LEDGER_FILES = {"data/real_kalshi_combos.jsonl"}

SKIP_DIR_NAMES = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv",
                  "site-packages", ".mypy_cache", ".ruff_cache", "catboost_info", ".cache",
                  "hf_cache", ".tox", "env", ".daex", ".freebuff"}
SKIP_DIR_SUBSTR = ("_libs", "site-packages")
SKIP_DIR_PREFIXES = ("data/raw", ".daex", ".freebuff")
PROTECTED_NAMES = {"game_model.py", "picks.py"}
SECRET_NAMES = {".env", ".secret", "credentials.json", "token.json", "cookies.json",
                "hosts.yml", ".netrc", ".git-credentials"}
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
BANK_PATTERNS = ("withdrawals*.json", "deposits*.json", "*withdrawal*", "*bank_statement*",
                 "*bankstatement*", "*bank_account*", "*routing_number*")
DB_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".duckdb")
KEEP_GENERATED = {"README.md", "DATA.md", "ARCHITECTURE.md", "DATA_MODEL.md", ".gitignore",
                  ".gitattributes", "db_snapshots"}

def is_db(name):
    low = name.lower()
    return (low.endswith(("-wal", "-shm", "-journal")) or low.endswith(DB_SUFFIXES)
            or ".db-" in low or ".sqlite-" in low or ".sqlite3-" in low or "box-store-snap" in low)

def is_secret_name(name):
    low = name.lower()
    if low in SECRET_NAMES or (low.startswith(".env") and not low.endswith(".example")):
        return True
    if low.endswith(SECRET_SUFFIXES) or low in {"id_rsa", "id_ed25519", "machine-key", ".machine-key"}:
        return True
    return False

def is_bank(name):
    low = name.lower()
    return any(fnmatch.fnmatch(low, p) for p in BANK_PATTERNS)

def skip_dir(rel, name):
    if name in SKIP_DIR_NAMES or any(s in name for s in SKIP_DIR_SUBSTR):
        return True
    low = name.lower()
    # Bulk raw captures and caches stay out of the lean mirror.
    if low == "raw" or low.endswith("_raw") or "cache" in low:
        return True
    return any(rel == p or rel.startswith(p + "/") for p in SKIP_DIR_PREFIXES)

def main():
    if DST.exists():
        for child in DST.iterdir():
            if child.name == ".git" or child.name in KEEP_GENERATED:
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
    DST.mkdir(parents=True, exist_ok=True)
    copied = 0; copied_bytes = 0
    excluded = []   # bulk / left out (for DATA.md)
    omitted = []    # secrets/protected/bank
    for dp, dns, fns in os.walk(SRC):
        rel_dir = os.path.relpath(dp, SRC)
        rel_dir = "" if rel_dir == "." else rel_dir
        for d in list(dns):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            full = Path(dp) / d
            if full.is_symlink():
                dns.remove(d); omitted.append({"path": rel + "/", "reason": "symlink dir"}); continue
            if skip_dir(rel, d):
                dns.remove(d)
                if rel.startswith("data/raw"):
                    excluded.append({"path": rel + "/", "reason": "bulk raw data", "bytes": None})
                else:
                    omitted.append({"path": rel + "/", "reason": "cache, venv, vendored libs, or secret dir"})
        for fn in fns:
            src = Path(dp) / fn
            rel = f"{rel_dir}/{fn}" if rel_dir else fn
            try:
                st = src.lstat()
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode):
                omitted.append({"path": rel, "reason": "symlink or special file"}); continue
            sz = st.st_size
            if fn in PROTECTED_NAMES or any(fn.startswith(p + ".") for p in ("game_model", "picks")) and fn.endswith((".pyc",)):
                omitted.append({"path": rel, "reason": "excluded protected file", "bytes": sz}); continue
            if is_secret_name(fn):
                omitted.append({"path": rel, "reason": "secret-like file", "bytes": sz}); continue
            if is_bank(fn):
                omitted.append({"path": rel, "reason": "bank/withdrawal/deposit record", "bytes": sz}); continue
            if is_db(fn):
                excluded.append({"path": rel, "reason": "database (see LFS snapshot list)", "bytes": sz}); continue
            ext = ("." + fn.rsplit(".", 1)[-1].lower()) if "." in fn else ""
            ledger = rel in LEDGER_FILES or rel.startswith(LEDGER_PREFIXES)
            if sz > MAX:
                excluded.append({"path": rel, "reason": "over 50 MB", "bytes": sz}); continue
            if ledger:
                keep = True
            elif ext in CODE_EXT:
                keep = True
            elif ext in DATA_EXT and sz <= SMALL_DATA:
                keep = True
            else:
                keep = False
            if not keep:
                excluded.append({"path": rel, "reason": "bulk data or per-run output", "bytes": sz}); continue
            dest = DST / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest, follow_symlinks=False)
            copied += 1; copied_bytes += sz
    REPORT.write_text(json.dumps({"copied_files": copied, "copied_bytes": copied_bytes,
                                  "excluded": excluded, "omitted": omitted}))
    print(f"copied {copied} files {copied_bytes/1e9:.3f} GB; excluded {len(excluded)} omitted {len(omitted)}")

if __name__ == "__main__":
    main()
