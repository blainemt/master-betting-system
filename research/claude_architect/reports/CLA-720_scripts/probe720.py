import json, sys, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts")
import replay690 as rp
legs, ev = rp.load(); rp.attach_events(legs, ev)
print(len(legs), len(ev))
print(json.dumps({k: v for k, v in legs[0].items() if k != "rel"}, default=str)[:800])
print(json.dumps(ev[0], default=list)[:600])
print(collections.Counter(r["mk"] for r in legs if r["s"] == "nba").most_common())
p = json.load(open("/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/placed690.json"))
print(type(p), (list(p.keys())[:20] if isinstance(p, dict) else len(p)))
