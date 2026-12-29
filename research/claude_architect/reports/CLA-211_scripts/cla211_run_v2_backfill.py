#!/usr/bin/env python3
"""CLA-211: run the v2 audit over every fully priced, fully graded core-sport ticket and write the shadow backfill."""
import json, collections, os, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE) + "/"
spec = importlib.util.spec_from_file_location("v2", os.path.join(HERE, "cla211_rule_audit_v2.py"))
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)

CORE = {"nba", "nhl", "nfl", "cbb", "cfb", "mlb"}
tl = [json.loads(l) for l in open(R + "CLA-175_scripts/tl.jsonl")]
bad = {r["tk"] for r in tl if r["sp"] not in CORE}
by = collections.defaultdict(list)
for r in tl:
    if r["tk"] not in bad:
        by[r["tk"]].append(r)
twin = {}
for ln in open(HERE + "/prot_twin_asof.jsonl"):
    r = json.loads(ln)
    if r.get("tm_asof") is not None and not r.get("after_tip"):
        twin[r["m"]] = r["tm_asof"]
n = 0
flags = collections.Counter()
tflags = collections.Counter()
pairs = collections.Counter()
dup = 0
rows = []
with open(HERE + "/combo_rule_audit_v2_backfill.jsonl", "w") as fh:
    for tk, L in by.items():
        if any(x["a"] is None for x in L):
            continue
        t = {"ticket_id": tk, "protected_picks": True, "asof_pt": L[0].get("ts"),
             "legs": [dict(market_ticker=x["m"], side=x["s"], ask=x["a"], **({"twin_mid": twin[x["m"]]} if x["m"] in twin else {})) for x in L]}
        a = v2.audit_ticket(t)
        y = {(x["m"], x["s"]): x["y"] for x in L}
        for l in a["legs"]:
            l["y"] = y[(l["market_ticker"], l["side"])]
            for f in l["flags"]:
                flags[f] += 1
        a["settled"] = True
        a["n_miss"] = sum(1 - l["y"] for l in a["legs"])
        a["ticket_hit"] = int(a["n_miss"] == 0)
        a["slate"] = L[0]["ld"]
        for f in a["flags"]:
            tflags[f] += 1
        for k, v in a["pair_counts"].items():
            pairs[k] += v
        dup += a["n_duplicate_legs"]
        rows.append(a)
        fh.write(json.dumps(a, separators=(",", ":")) + "\n")
        n += 1
print("tickets audited", n, "ticket hits", sum(a["ticket_hit"] for a in rows), "duplicate legs removed", dup)
print("leg flags", dict(flags))
print("ticket flags", dict(tflags))
print("pair counts", dict(pairs))
print("sum p_survive_ask %.2f  struct_ask %.2f  p_survive_leg %.2f" % (
    sum(a["p_survive_ask"] for a in rows), sum(a["p_survive_struct_ask"] for a in rows), sum(a["p_survive_leg"] for a in rows)))
s90 = [l for a in rows for l in a["legs"] if l["p_leg"] >= 0.90]
in90 = [l for l in s90 if "PROT_FLOOR_SOFT" not in l["flags"]]
out90 = [l for l in s90 if "PROT_FLOOR_SOFT" in l["flags"]]
for lab, S in (("ticket-legs counted in the 90%+ set", in90), ("ticket-legs at 90c+ kept out of it (soft protected floor)", out90)):
    print(lab, len(S), "hit %.1f" % (100 * sum(l["y"] for l in S) / len(S)), "mean p_leg %.1f" % (100 * sum(l["p_leg"] for l in S) / len(S)))
