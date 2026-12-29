"""CLA-639 p3: placed legs vs the Kalshi price path around placement.

Input: CLA-209_scripts/pf.jsonl (2,889 unique placed legs Dec 1-26 joined to the tracker row in force at
placement; side-specific quotes). Fields: mid (side mid at placement), fmid (first tracker mid),
dmid (last change before placement), ca (minutes since that change), ttip (minutes to tip, <0 = after),
clmid (last pre-game mid), y (1 = leg hit).
Measures hit - mid (pp) with date-clustered SE, by pre-placement drift, last change, post-placement drift
(not decision-time: used for re-quote design and post-mortem) and by time to tip.
"""
import json, math, collections
import numpy as np

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-639_scripts/"
rows = [json.loads(l) for l in open(R + "CLA-209_scripts/pf.jsonl")]
rows = [r for r in rows if r.get("y") in (0, 1) and r.get("mid") is not None and r["mid"] > 0]


def cs(rs, f):
    """mean of f over rows with date-clustered SE (D/(D-1))."""
    v = [(r["d"], f(r)) for r in rs]
    n = len(v)
    if n == 0:
        return None
    m = sum(x for _, x in v) / n
    g = collections.defaultdict(float)
    for d, x in v:
        g[d] += x - m
    D = len(g)
    se = math.sqrt(D / (D - 1) * sum(s * s for s in g.values())) / n if D > 1 else float("nan")
    return {"n": n, "D": D, "mean_pp": round(100 * m, 2), "se_pp": round(100 * se, 2)}


def hm(r):
    return r["y"] - r["mid"]


def brier(rs, p):
    return sum((r["y"] - p(r)) ** 2 for r in rs) / len(rs)

out = {}
pre = [r for r in rows if r["ttip"] is not None and r["ttip"] > 0]
out["n_all"] = len(rows)
out["n_pre"] = len(pre)
groups = {"nba_nhl": [r for r in pre if r["sport"] in ("nba", "nhl")], "ncaab": [r for r in pre if r["sport"] == "ncaab"]}
for gname, G in groups.items():
    res = {"all": cs(G, hm)}
    # pre-placement drift since first tracker quote (toward side = positive)
    def drift(r):
        return None if r.get("fmid") is None else r["mid"] - r["fmid"]
    for lo, hi, nm in ((-9, -0.03, "pre_drift<=-3c"), (-0.03, -0.0099, "pre_drift-1..-3c"), (-0.0099, 0.0099, "pre_flat"),
                       (0.0099, 0.03, "pre_drift+1..+3c"), (0.03, 9, "pre_drift>=+3c")):
        s = [r for r in G if drift(r) is not None and lo < drift(r) <= hi]
        res[nm] = cs(s, hm)
    # last change kind and recency (decision-time)
    for k in ("px_up", "px_dn", "px_flat", "model_only", "first"):
        res["kind_" + k] = cs([r for r in G if r["kind"] == k], hm)
    res["recent_dn_le35m"] = cs([r for r in G if r["kind"] == "px_dn" and r["ca"] is not None and r["ca"] <= 35], hm)
    res["recent_up_le35m"] = cs([r for r in G if r["kind"] == "px_up" and r["ca"] is not None and r["ca"] <= 35], hm)
    # time to tip at placement
    for lo, hi, nm in ((0, 30, "ttip_0-30m"), (30, 90, "ttip_30-90m"), (90, 240, "ttip_90-240m"), (240, 1e9, "ttip_240m+")):
        s = [r for r in G if lo <= r["ttip"] < hi]
        res[nm] = cs(s, hm)
        # post-placement path: how often the market moved against the side by 3c+ before tip
        s2 = [r for r in s if r.get("clmid") is not None]
        if s2:
            adv = [r for r in s2 if r["clmid"] - r["mid"] <= -0.03]
            fav = [r for r in s2 if r["clmid"] - r["mid"] >= 0.03]
            res[nm + "_post"] = {"n": len(s2), "adv3c_share": round(len(adv) / len(s2), 3),
                                 "fav3c_share": round(len(fav) / len(s2), 3),
                                 "mean_abs_move_c": round(100 * float(np.mean([abs(r["clmid"] - r["mid"]) for r in s2])), 2)}
    # post-placement drift buckets (hindsight; tells the cost of staleness)
    post = [r for r in G if r.get("clmid") is not None]
    for lo, hi, nm in ((-9, -0.03, "post_adv>=3c"), (-0.03, -0.0099, "post_adv1-3c"), (-0.0099, 0.0099, "post_flat"),
                       (0.0099, 0.03, "post_fav1-3c"), (0.03, 9, "post_fav>=3c")):
        s = [r for r in post if lo < r["clmid"] - r["mid"] <= hi]
        res[nm] = cs(s, hm)
        res[nm + "_vs_close"] = cs(s, lambda r: r["y"] - r["clmid"])
    # Brier: placement mid vs last pre-game mid (how much the re-quote is worth)
    if post:
        res["brier_mid_at_place"] = round(brier(post, lambda r: r["mid"]), 5)
        res["brier_close_mid"] = round(brier(post, lambda r: r["clmid"]), 5)
        res["n_post"] = len(post)
    out[gname] = res

# 90c+ zone only (the live-ticket zone), NBA+NHL
Z = [r for r in groups["nba_nhl"] if r["mid"] >= 0.88]
z = {"all": cs(Z, hm)}
for lo, hi, nm in ((-9, -0.0099, "pre_drift_against"), (-0.0099, 0.0099, "pre_flat"), (0.0099, 9, "pre_drift_toward")):
    z[nm] = cs([r for r in Z if r.get("fmid") is not None and lo < r["mid"] - r["fmid"] <= hi], hm)
for lo, hi, nm in ((-9, -0.02, "post_adv>=2c"), (-0.02, 0.02, "post_within2c"), (0.02, 9, "post_fav>=2c")):
    z[nm] = cs([r for r in Z if r.get("clmid") is not None and lo < r["clmid"] - r["mid"] <= hi], hm)
out["nba_nhl_mid88plus"] = z

# after-tip placements (live state) for reference
post_tip = [r for r in rows if r["ttip"] is not None and r["ttip"] <= 0]
out["after_tip"] = {"all": cs(post_tip, hm), "nba_nhl": cs([r for r in post_tip if r["sport"] in ("nba", "nhl")], hm),
                    "tipping_0_15": cs([r for r in post_tip if r["ttip"] > -15], hm),
                    "inplay_15plus": cs([r for r in post_tip if r["ttip"] <= -15], hm)}
json.dump(out, open(OUT + "p3_out.json", "w"), indent=1)
print(json.dumps(out, indent=1))
