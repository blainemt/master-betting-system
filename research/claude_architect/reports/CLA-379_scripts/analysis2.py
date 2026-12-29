"""CLA-379 pass 2: multiplier efficiency (kappa) by ask band, and a leg-lint replay on placed tickets.

kappa_real = ln(ask) / ln(hit): share of the paid log-multiplier that the leg's true hit rate earns back.
A leg with kappa 1 costs exactly what it pays; below 1 it pays less multiplier than it costs in win chance.
"""
import json, math, collections

R = "/workspace/master-betting/research/claude_architect/reports/"


def load(p):
    with open(R + p) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def window(d):
    return "train" if d <= "2026-12-16" else "test" if d <= "2026-12-25" else "hold" if d == "2026-12-26" else "sealed"


out = {}
trk = [r for r in load("CLA-274_scripts/panel_trk26.jsonl") if r["a"] is not None and r["b"] is not None and 0 < r["b"] <= r["a"] <= 0.99]
K = {}
for w in ["train", "test"]:
    for lo, hi, lab in [(0.80, 0.85, "80-84"), (0.85, 0.90, "85-89"), (0.90, 0.95, "90-94"), (0.95, 0.98, "95-97"), (0.98, 1.0, "98-99")]:
        sub = [r for r in trk if window(r["d"]) == w and lo <= r["a"] < hi - 1e-9 and round((r["a"] - r["b"]) * 100) <= 5]
        if len(sub) < 50:
            continue
        n = len(sub)
        h = sum(r["y"] for r in sub) / n
        a = sum(r["a"] for r in sub) / n
        m = sum((r["a"] + r["b"]) / 2 for r in sub) / n
        # sum of log terms (ticket-relevant): efficiency of the band in log space
        la = sum(math.log(r["a"]) for r in sub) / n
        lh = math.log(h) if h < 1 else None
        K[w + "|" + lab] = {"n": n, "hit": round(100 * h, 2), "ask": round(100 * a, 2), "mid": round(100 * m, 2),
                            "kappa_real": None if lh is None else round(la / lh, 3),
                            "log_mult_per_leg": round(-la, 4),
                            "legs_for_100x": round(math.log(100) / (-la), 1),
                            "p_win_100x_at_hit": None if lh is None else round(math.exp(lh * math.log(100) / (-la)), 4)}
out["kappa"] = K

# ---- lint replay on placed ticket legs (CLA-361 tickets, Nov 30 - Dec 26)
TK = load("CLA-361_scripts/tickets.jsonl")
def lint(l):
    v = []
    a = l.get("a")
    if a is None:
        v.append("NO_PRICE")
        return v
    if a >= 0.98:
        v.append("V_98C")
    if l["cls"].startswith("PLAYER_YES") and "PROT" not in l["cls"] and "PROT" not in l["k"]:
        v.append("V_STD_YES_PROP")
    if ("PROT" in l["k"] or "PROT" in l["cls"]) and l["s"] == "yes" and a < 0.96:
        v.append("V_PROT_YES_LT96")
    if a < 0.85:
        v.append("V_LT85")
    if l.get("sp") == "ncaab":
        v.append("V_NCAAB_LIVE")
    return v

agg = collections.defaultdict(lambda: {"n": 0, "y": 0, "a": 0.0})
cls_seen = collections.Counter()
for t in TK:
    for l in t["legs"]:
        cls_seen[l["cls"]] += 1
        if l.get("a") is None or l.get("y") is None:
            continue
        v = lint(l)
        keyset = ["ALL", "PASS" if not v else "FAIL"] + v
        for k in keyset:
            agg[k]["n"] += 1
            agg[k]["y"] += l["y"]
            agg[k]["a"] += l["a"]
out["lint_legs"] = {k: {"n": v["n"], "hit": round(100 * v["y"] / v["n"], 2), "ask": round(100 * v["a"] / v["n"], 2),
                        "gap": round(100 * (v["y"] - v["a"]) / v["n"], 2)} for k, v in agg.items()}
out["leg_classes"] = dict(cls_seen)
tp = 0
for t in TK:
    if all(not lint(l) for l in t["legs"]):
        tp += 1
out["tickets_all_pass"] = tp
out["tickets"] = len(TK)

# ---- realized vs ask expectation per ticket under lint-only legs (counterfactual: drop failing legs)
cf = {"tickets": 0, "exp_win_ask_all": 0.0, "exp_win_ask_pass_only": 0.0, "won_pass_only": 0, "won_actual": 0}
for t in TK:
    legs = [l for l in t["legs"] if l.get("a") is not None and l.get("y") is not None]
    if not legs:
        continue
    cf["tickets"] += 1
    cf["exp_win_ask_all"] += math.prod(l["a"] for l in legs)
    keep = [l for l in legs if not lint(l)]
    if keep:
        cf["exp_win_ask_pass_only"] += math.prod(l["a"] for l in keep)
        cf["won_pass_only"] += int(all(l["y"] == 1 for l in keep))
    cf["won_actual"] += int(t["won"])
out["counterfactual"] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in cf.items()}

with open(R + "CLA-379_scripts/results2.json", "w") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps(out["kappa"], indent=0))
print(json.dumps(out["lint_legs"]))
print(out["leg_classes"], out["tickets_all_pass"], out["tickets"], out["counterfactual"])
