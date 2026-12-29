"""CLA-025 q00: read-only inventory of inputs (parquet/CSV/JSON/markdown only; no SQLite)."""
import json
import os
import sys

ROOT = "/workspace/master-betting"


def show_queue():
    q = json.load(open(os.path.join(ROOT, "research/claude_architect/queue.json")))
    items = q if isinstance(q, list) else (q.get("items") or q.get("queue") or q.get("briefs") or [])
    print("queue type", type(q).__name__, "n", len(items))
    for it in items:
        if isinstance(it, dict):
            print(it.get("id"), "|", it.get("status"), "|", (it.get("title") or "")[:110])
    for it in items:
        if isinstance(it, dict) and it.get("id") == "CLA-025":
            print(json.dumps(it, indent=1)[:6000])


def show_kenpom():
    d = os.path.join(ROOT, "data/_guardian_paid_feeds/kenpom/2026-12-26")
    print(open(os.path.join(d, "manifest.json")).read())
    for f in sorted(os.listdir(d)):
        if f.endswith(".csv"):
            with open(os.path.join(d, f)) as fh:
                lines = fh.readlines()
            print("==", f, "rows", len(lines) - 1)
            print(lines[0].strip())
            print(lines[1].strip())
            print(lines[2].strip())


def show_parquets():
    import duckdb

    con = duckdb.connect()
    base = os.path.join(ROOT, "data/cbb")
    for f in sorted(os.listdir(base)):
        if f.endswith(".parquet"):
            p = os.path.join(base, f)
            try:
                n = con.execute(f"select count(*) from read_parquet('{p}')").fetchone()[0]
                cols = con.execute(f"describe select * from read_parquet('{p}')").fetchall()
                print("==", f, "rows", n, "size_mb", round(os.path.getsize(p) / 1e6, 2))
                print("   ", ", ".join(f"{c[0]}:{c[1]}" for c in cols))
            except Exception as e:  # noqa
                print("==", f, "ERR", e)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("queue", "all"):
        show_queue()
    if what in ("kenpom", "all"):
        show_kenpom()
    if what in ("parquet", "all"):
        show_parquets()
