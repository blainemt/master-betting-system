import json, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts")
import replay690 as rp
legs, ev = rp.load(); rp.attach_events(legs, ev)
def flag(r, lo, hi):
    return any(e["rel"] == "teammate" and e["kind"] == "out" and lo <= e["age1"] < hi for e in r["rel"])
out = {}
for band, lo_ in (("85_90", (0.85, 0.90)), ("90p", (0.90, 1.0))):
    P = rp.panel(legs, lo=lo_[0], hi=lo_[1])
    for a, b in ((60, 180), (180, 360)):
        for s in ("yes", "no"):
            out["%s_%d_%d_%s" % (band, a, b, s)] = rp.cell([r for r in P if r["sd"] == s and flag(r, a, b)])
json.dump(out, open(rp.OUT + "lead690b_out.json", "w"), indent=1)
for k, v in out.items():
    print(k, json.dumps(v))
