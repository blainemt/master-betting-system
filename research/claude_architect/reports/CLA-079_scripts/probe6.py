"""CLA-079 probe 6: requote log structure, GB-145 flat extract schema, KMS-14 pairs schema."""
import json, sys, collections, os
base = sys.argv[1]
p = os.path.join(base, "research/bankroll_scaling/safe_leg_requote_log.jsonl")
L = [json.loads(l) for l in open(p) if l.strip()]
print("events", collections.Counter(r.get("event") for r in L).most_common(30))
print("sources", collections.Counter(r.get("source") for r in L).most_common(40))
def slim(r):
    o = {}
    for k, v in r.items():
        s = json.dumps(v)
        if k == "legs" and isinstance(v, list):
            o[k] = "<list %d> first=%s" % (len(v), json.dumps(v[0])[:400])
        else:
            o[k] = v if len(s) < 300 else s[:300] + "..."
    return json.dumps(o)
seen = set()
for r in L:
    k = (r.get("event"), "quotes" in r, "best_yes" in r, "n_quotes" in r, "best" in r, "variants" in r)
    if k in seen:
        continue
    seen.add(k)
    print("----", k)
    print(slim(r)[:2500])
p = os.path.join(base, "research/claude_architect/reports/CLA-076_scripts/rfq_flat.jsonl")
G = [json.loads(l) for l in open(p) if l.strip()]
print("gb145 flat rows", len(G))
print(json.dumps(G[0])[:1500])
p = os.path.join(base, "research/market_scout/combo_multiplier_mechanics_2026-12-26.json")
d = json.load(open(p))
print("pairs_detail n", len(d["pairs_detail"]))
print(json.dumps(d["pairs_detail"][0])[:1200])
print("fills_detail n", len(d["fills_detail"]))
print(json.dumps(d["fills_detail"][-1])[:1200])
print("q1_quote_rounds", json.dumps(d["q1_quote_rounds"])[:1900])
