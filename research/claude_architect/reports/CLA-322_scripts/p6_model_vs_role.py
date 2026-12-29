"""CLA-322 p6: stored production model_p vs role-table rate vs quote on Dec 27 receiver legs (pre-bet fields only)."""
import json, glob, sys, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts")
import cla322_receiver_leg_rules as E
R = "/workspace/master-betting/research/claude_architect/reports/"
S = R + "CLA-322_scripts/"
hist = [r for r in E.load_jsonl(R + "CLA-227_scripts/stage_b_asof.jsonl") if r.get("kind") == "hist"]
feed = E.load_jsonl(R + "CLA-227_scripts/shadow_nfl11_2026w16.jsonl")
table = E.build_role_table(hist)
def mean(x):
    x = [v for v in x if v is not None]
    return round(sum(x) / len(x), 4) if x else None
def block(rows, name):
    rc = [r for r in rows if r["fam"] == "rc" and r.get("p_role") is not None]
    out = {"n": len(rc), "model_p_present": sum(1 for r in rc if r["model_p"] is not None), "mean_ask": mean([r["ask"] for r in rc]), "mean_mid": mean([r["mid"] for r in rc]),
           "mean_model_p": mean([r["model_p"] for r in rc]), "mean_p_role": mean([r["p_role"] for r in rc]),
           "model_p>=.90": sum(1 for r in rc if r["model_p"] is not None and r["model_p"] >= 0.90),
           "model_p<.85": sum(1 for r in rc if r["model_p"] is not None and r["model_p"] < 0.85),
           "ask-p_role>=.10": sum(1 for r in rc if r["ask"] is not None and r["ask"] - r["p_role"] >= 0.10),
           "ask-model_p>=.05": sum(1 for r in rc if r["ask"] is not None and r["model_p"] is not None and r["ask"] - r["model_p"] >= 0.05)}
    bt = {}
    for t in ("ELITE", "CORE", "FRINGE", "PART"):
        x = [r for r in rc if r["tier"] == t]
        if x:
            bt[t] = {"n": len(x), "ask": mean([r["ask"] for r in x]), "model_p": mean([r["model_p"] for r in x]), "p_role": mean([r["p_role"] for r in x])}
    out["by_tier"] = bt
    print(name, json.dumps(out))
    return out
res = {}
pool = json.load(open("/workspace/master-betting/data/prewarm_pool/pool_20261227T0805.json"))
rows = E.tag_legs(pool["legs"], feed, table, floor=0.90)
res["pool0805"] = block(rows, "pool0805")
src = collections.Counter()
for l in pool["legs"]:
    if str(l.get("series", "")).startswith("KXNFLREC"):
        src[(l.get("prob_source"), l.get("model_source"), l.get("model_method"))] += 1
print("pool prob sources", {str(k): v for k, v in src.items()})
res["pool_prob_sources"] = {str(k): v for k, v in src.items()}
uniq = {}
for fp in sorted(glob.glob("/workspace/master-betting/data/real_bets/2026-12-27_*.json")):
    d = json.load(open(fp))
    for r in E.tag_legs(d.get("legs") or [], feed, table, floor=0.90):
        if r["fam"] == "rc":
            uniq.setdefault(r["ticker"], r)
res["d27_placed_unique"] = block(list(uniq.values()), "d27_placed")
exp_role = sum(r["p_role"] for r in uniq.values() if r.get("p_role") is not None)
exp_ask = sum(r["ask"] for r in uniq.values() if r.get("p_role") is not None)
exp_model = sum(r["model_p"] for r in uniq.values() if r.get("p_role") is not None and r["model_p"] is not None)
res["sealed_forecast_22_legs"] = {"expected_hits_role_table": round(exp_role, 2), "expected_hits_ask": round(exp_ask, 2), "expected_hits_model_p_where_present": round(exp_model, 2)}
print(json.dumps(res["sealed_forecast_22_legs"]))
for r in sorted(uniq.values(), key=lambda x: (str(x.get("team")), x["player"])):
    print("  %-20s %-4s %-5s ask=%-5s model_p=%-7s p_role=%-7s %s" % (r["player"], r["market"], r["rung"], r["ask"], r["model_p"], r.get("p_role"), r["tier"]))
json.dump(res, open(S + "p6_out.json", "w"), indent=1)
