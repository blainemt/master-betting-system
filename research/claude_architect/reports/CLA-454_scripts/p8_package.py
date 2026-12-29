"""P8: combined package on Dec 16-26 (the *PROT era) and all dates:
   PKG = drop *PROT YES < 96c, then payout-neutral trim (lowest ask first) to g_wf^-1(F_after),
   where F_after = curve-scaled fill after the veto. Realized wins and curve E[$ back per $1].
   Also lists the V_PROT96 rescued tickets in P3 with posted before/after and predicted payout."""
import json, math, os, sys, collections
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import rfq_mult_shadow as R  # noqa: E402
T = {json.loads(l)["tk"]: json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))}
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
A4 = [json.loads(l) for l in open(os.path.join(D, "a4_tickets.jsonl"))]
FC = json.load(open(os.path.join(D, "a3_fills_curves.json")))
curves = FC["curves"]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)


def curve_for(d):
    ks = [k for k in curves if k < d]
    return curves[max(ks)] if ks else None


agg = collections.defaultdict(collections.Counter)
resc = []
for r in A4:
    t = T[r["tk"]]
    d = t["ld"]
    beta = curve_for(d)
    legs = byT[t["tk"]]
    F = t["contracts"] / t["stake"]
    M0 = 1 / t["A"]
    keep = [l for l in legs if not (l["cls"] == "PROT_YES" and l["a"] < 0.96)] or legs
    M1 = math.prod(1 / l["a"] for l in keep)
    F1 = F if len(keep) == len(legs) else min(F * R.g(beta, M1) / R.g(beta, M0), R.g(beta, M1))
    Mneed = R.g_inv(beta, F1) or M1
    k2 = list(keep); M2 = M1
    for l in sorted(keep, key=lambda l: l["a"]):
        if M2 <= Mneed * 1.0001 or len(k2) <= 1:
            break
        k2.remove(l); M2 /= 1 / l["a"]
    won0 = t["won_legs"]
    won2 = all(l["y"] == 1 for l in k2)
    won1 = all(l["y"] == 1 for l in keep)
    per = "P3" if d >= "2026-12-16" else "P12"
    for p in (per, "ALL"):
        A = agg[p]
        A["n"] += 1; A["won0"] += int(won0); A["won_veto"] += int(won1); A["won_pkg"] += int(won2)
        A["stake"] += t["stake"]
        A["ret0"] += t["contracts"] if won0 else 0
        A["ret_pkg"] += (t["stake"] * F1 if won2 else 0)
        A["legs0"] += len(legs); A["legs_pkg"] += len(k2)
    if per == "P3" and won1 and not won0:
        resc.append({"tag": t["tag"], "n0": len(legs), "n_after": len(keep), "posted0": round(M0, 1), "posted_after": round(M1, 1),
                     "actual_fill": round(F, 1), "pred_fill_after": round(F1, 1), "stake": t["stake"], "pkg_win": won2})
print(json.dumps({k: dict(v) for k, v in agg.items()}, indent=1))
for x in resc:
    print(x)
json.dump({"agg": {k: dict(v) for k, v in agg.items()}, "p3_veto_rescued": resc}, open(os.path.join(D, "a8_out.json"), "w"), indent=1)
