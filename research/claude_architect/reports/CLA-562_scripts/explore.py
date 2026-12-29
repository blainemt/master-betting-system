"""CLA-562 quick look at extract formats (read-only, sibling jsonl extracts only)."""
import json, collections, sys
R = "/workspace/master-betting/research/claude_architect/reports/"

def rows(p):
    with open(R + p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)

c = collections.Counter(); ex = {}
for r in rows("CLA-264_scripts/panel_cls.jsonl"):
    if r.get("qc") == "TIGHT":
        c[(r["sp"], r["se"], r["sd"])] += 1
        ex.setdefault(r["se"], r["l"])
for k, v in sorted(c.items()):
    print(k, v)
print(ex)
print("dates", sorted({r["d"] for r in rows("CLA-264_scripts/panel_cls.jsonl")})[:3], "...")

ev = list(rows("CLA-114_scripts/ev.jsonl"))
print("ev", len(ev), ev[0])
print(collections.Counter(str(e.get("sp", e.get("sport", e.get("s")))) for e in ev))

a3 = list(rows("CLA-550_scripts/a3_games_unified.jsonl"))
cc = collections.Counter((r["sp"], r["d"][:4]) for r in a3)
for k, v in sorted(cc.items()):
    print(k, v)
print(a3[0], [r for r in a3 if r["sp"] == "nhl"][:1], [r for r in a3 if r["sp"] == "mlb"][:1])
fl = list(rows("CLA-090_scripts/legs_fl.jsonl"))
print(collections.Counter((r["s"], r["sd"]) for r in fl))
print([r for r in fl if r["s"] == "nba"][:1])
print(sorted({r["tk"].split("-")[0] for r in fl}))
