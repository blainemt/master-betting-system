"""Profile inputs for CLA-426 (read-only, JSONL extracts only)."""
import json, collections, os

R = "/workspace/master-betting/research/claude_architect/reports"
rows = [json.loads(l) for l in open(f"{R}/CLA-305_scripts/ticket_legs_rung.jsonl")]
print(len(rows), len({r["tk"] for r in rows}), min(r["ld"] for r in rows), max(r["ld"] for r in rows))
c = collections.Counter((r["sp"], r["m"].split("-")[0], r["s"], r["prot"]) for r in rows if r["sp"] == "nba")
for k, v in sorted(c.items(), key=lambda x: -x[1]):
    print(k, v)
print(collections.Counter(r["sp"] for r in rows))
print(list(rows[0].keys()))
g = open(f"{R}/CLA-147_scripts/g147.jsonl").readline()
print(g[:1500])
d = json.loads(g)
print(list(d.keys()))
print(len(os.listdir("/workspace/master-betting/data/raw/nba_v2/summary")))
for fn in ["CLA-088_scripts/legs_u.jsonl", "CLA-421_scripts/dabble421.jsonl"]:
    l = open(f"{R}/{fn}").readline()
    print(fn, l[:700])
