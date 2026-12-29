"""CLA-435 s00b: shape of the CLA-090 tracker leg table (universe for passed-winner checks)."""
import json, collections

rows = [json.loads(l) for l in open("research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl")]
print(len(rows))
print(collections.Counter((r["s"], r["m"], r["sd"]) for r in rows).most_common(40))
print("tip range", min(r["tip"] for r in rows if r.get("tip")), max(r["tip"] for r in rows if r.get("tip")))
print("lt<tip", collections.Counter((r.get("lt") or "") < (r.get("tip") or "") for r in rows))
print("hit", collections.Counter(r.get("hit") for r in rows))
print(sorted(rows[0].keys()))
ex = [r for r in rows if r["s"] == "nba"][:2]
print(ex)
