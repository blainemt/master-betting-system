"""Compare the real CLA-794 v2 prototype output with v3's embedded v2 tier, and list in-play / S rows."""
import json, collections, os
HERE = os.path.dirname(os.path.abspath(__file__))
v3 = [json.loads(l) for l in open(os.path.join(HERE, "shadow_v3_pool_20261229T2353.jsonl"))]
v2 = [json.loads(l) for l in open(os.path.join(HERE, "shadow_v2_cla794_pool_20261229T2353.jsonl"))]
assert len(v2) == len(v3)
mism = [(a["ticker"], a["side"], a["tier"], b["v2_tier"]) for a, b in zip(v2, v3)
        if a["ticker"] == b["ticker"] and a["tier"] != b["v2_tier"]]
print("v2 file tiers", collections.Counter(r["tier"] for r in v2))
print("v2 file NHL cap", sum("NHL_DOG6_CAP" in r.get("info", []) for r in v2))
print("mismatch v2 file vs v3 v2_tier", len(mism), mism[:10])
print("v3 tiers", collections.Counter(r["tier"] for r in v3))
print("v3 changes", collections.Counter(f'{r["v2_tier"]}->{r["tier"]}' for r in v3 if r["v2_tier"] != r["tier"]))
print("inplay", [(r["ticker"], r["sport"], r["tier"]) for r in v3 if "INPLAY" in r["flags"]])
print("S", [(r["ticker"], r["sport"], r["est"], r["v2_tier"]) for r in v3 if r["tier"] == "S"])
F2 = [r for r in v2 if r["tier"] == "F"]
print("v2 F", len(F2), "of which blocked in v3", sum(1 for a, b in zip(v2, v3) if a["tier"] == "F" and b["tier"] == "X"),
      "NCAAB", sum(1 for a, b in zip(v2, v3) if a["tier"] == "F" and b["tier"] == "X" and b["sport"] == "NCAAB"))
