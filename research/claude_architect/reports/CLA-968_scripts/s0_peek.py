"""CLA-968 s0: print shape, keys, date range of candidate panels (sibling extracts, JSONL only)."""
import json, sys, os, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
files = [
    "CLA-952_scripts/u_trk.jsonl", "CLA-952_scripts/u_per.jsonl", "CLA-952_scripts/u_mlb.jsonl",
    "CLA-952_scripts/u_plc.jsonl", "CLA-961_scripts/m961_mlb.jsonl", "CLA-961_scripts/m961_per.jsonl",
    "CLA-957_scripts/lf957.jsonl", "CLA-781_scripts/g781.jsonl",
    "CLA-573_scripts/agree_book_rows.jsonl", "CLA-573_scripts/clv_book_rows.jsonl",
    "CLA-957_scripts/lk957.jsonl",
]
for f in files:
    p = R + f
    if not os.path.exists(p):
        print("MISSING", f); continue
    n = 0; first = None; dmin = "9"; dmax = "0"; keys = collections.Counter()
    with open(p) as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            r = json.loads(line); n += 1
            if first is None: first = r
            for k in r: keys[k] += 1
            d = r.get("d") or r.get("date") or r.get("dt") or r.get("slate") or ""
            if isinstance(d, str) and d:
                dmin = min(dmin, d[:10]); dmax = max(dmax, d[:10])
    print("==", f, "rows", n, "dates", dmin, dmax)
    print("   keys", dict(keys))
    print("   first", json.dumps(first)[:600])
