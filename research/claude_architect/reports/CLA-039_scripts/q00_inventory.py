#!/usr/bin/env python3
"""CLA-039 q00: inventory of readable (non-SQLite) inputs: queue entry, box-score
parquet/CSV files, availability snapshots. Read-only."""
import json
import os
import sys

ROOT = "/workspace/master-betting"


def queue_entry():
    try:
        q = json.load(open(os.path.join(ROOT, "research/claude_architect/queue.json")))
    except Exception as e:  # noqa
        print("queue err", e)
        return
    items = q if isinstance(q, list) else (q.get("items") or q.get("queue") or q.get("briefs") or [])
    for it in items:
        if isinstance(it, dict) and it.get("id") == "CLA-039":
            print(json.dumps(it, indent=1)[:5000])


def walk(exts, skip_dirs, max_print=400, min_size=0, name_filter=None):
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in skip_dirs and not d.startswith(".git")]
        for f in fn:
            if f.lower().endswith(exts):
                p = os.path.join(dp, f)
                try:
                    s = os.path.getsize(p)
                except OSError:
                    continue
                if s >= min_size and (name_filter is None or name_filter(p.lower())):
                    out.append((s, p))
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "queue"
    if mode == "queue":
        queue_entry()
    elif mode == "parquet":
        res = walk((".parquet",), {"node_modules", "__pycache__", "venv", ".venv"})
        # aggregate by directory
        agg = {}
        for s, p in res:
            d = os.path.dirname(p)
            a = agg.setdefault(d, [0, 0, None])
            a[0] += 1
            a[1] += s
            a[2] = os.path.basename(p)
        for d, (n, s, ex) in sorted(agg.items(), key=lambda kv: -kv[1][1])[:150]:
            print(f"{n:6d} {s/1e6:10.1f}MB {d.replace(ROOT+'/', '')}  e.g. {ex}")
    elif mode == "csv":
        kw = ("box", "player", "gamelog", "game_log", "minutes", "injur", "pbp", "play_by", "roster", "snap", "toi",
              "inactive", "lineup", "availability", "nba", "nfl", "nhl")
        res = walk((".csv", ".csv.gz"), {"node_modules", "__pycache__", "venv", ".venv"},
                   name_filter=lambda p: any(k in p for k in kw))
        agg = {}
        for s, p in res:
            d = os.path.dirname(p)
            a = agg.setdefault(d, [0, 0, None])
            a[0] += 1
            a[1] += s
            a[2] = os.path.basename(p)
        for d, (n, s, ex) in sorted(agg.items(), key=lambda kv: -kv[1][1])[:150]:
            print(f"{n:6d} {s/1e6:10.1f}MB {d.replace(ROOT+'/', '')}  e.g. {ex}")
    elif mode == "top":
        for name in sorted(os.listdir(ROOT)):
            p = os.path.join(ROOT, name)
            print(("d " if os.path.isdir(p) else "f ") + name)
    elif mode == "ls":
        d = os.path.join(ROOT, sys.argv[2])
        names = sorted(os.listdir(d))
        print(len(names), "entries")
        lim = int(sys.argv[3]) if len(sys.argv) > 3 else 200
        for n in names[:lim]:
            p = os.path.join(d, n)
            print(("d " if os.path.isdir(p) else f"f {os.path.getsize(p):>12d} ") + n)
