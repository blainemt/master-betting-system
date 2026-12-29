"""CLA-776 a6: placement-time live audit of the Dec 25 loss cluster named in CLA-732 section 6
(D. Jones Jr. NO ceilings and the MIA 8+ rebounds *PROT leg). Reads a4_copies.jsonl and p776.jsonl.
Output: a6_out.json"""
import json, os, sys, collections, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import common as C

P = {(o["tk"], o["l"]): o for o in C.load()}
cs = [json.loads(x) for x in open(f"{C.R}/CLA-776_scripts/a4_copies.jsonl")]
PT = dt.timezone(dt.timedelta(hours=-8))
out = {}
targets = [l for l in {c["l"] for c in cs if c["d"] == "2026-12-25"} if ("DJONES" in l and ":no" in l)]
mia = [l for l in {c["l"] for c in cs if c["d"] == "2026-12-25" and c["y"] == 0} if "REBPROT" in l and "-MIA" in l]
for l in sorted(targets + mia):
    rs = sorted([c for c in cs if c["l"] == l and c["d"] == "2026-12-25"], key=lambda c: c["t"])
    o = P.get((rs[0]["tk"], l), {})
    out[l] = {"y": rs[0]["y"], "copies_timed": len(rs),
              "fc_mean": o.get("fc_mean"), "fc_med": o.get("fc_med"), "fc_p_side": o.get("fc_pside"), "inj": o.get("inj"),
              "copies": [{"pt_local": dt.datetime.fromtimestamp(c["t"], PT).strftime("%H:%M"), "tk": c["tk"][-6:], "a": c["a"],
                          "lead_min": c["lead"], "rank": c["r"], "wave": c["wave"], "cap732": c["cap732"], "recert": c["recert"],
                          "hand": c["hand"]} for c in rs]}
# untimed copies of the same legs (tickets with no placement stamp), from p776
for l in out:
    out[l]["copies_untimed"] = sum(1 for (tk, ll), o in P.items() if ll == l and o.get("t") is None and o["d"] == "2026-12-25")
json.dump(out, open(f"{C.R}/CLA-776_scripts/a6_out.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:7000])
