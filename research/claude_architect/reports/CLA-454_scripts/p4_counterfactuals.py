"""P4: two-sided ticket counterfactuals for the RFQ-multiplier failure modes (Dec 26 and earlier).

All rules use only pre-bet information: leg asks, same-game structure, leg class, and a credit
curve and calibration offsets fitted on EARLIER slate dates only (walk-forward).

Rules
  PN_*   payout-neutral trim: actual fill multiple F; M_need = smallest posted M with g_wf(M) >= F
         (g_wf = walk-forward fill curve, capped at its plateau); remove legs until posted <= M_need.
         Orders: low = lowest ask first; waste = highest walk-forward waste first; build = drop from the end.
  CAP_K  posted cap K (20, 100, 300): trim (waste order) until posted <= K; payout = g_wf(M').
  V_SGPROT  drop same-game added *PROT YES legs (RFQ finding 2 plus the PROT under-hit).
  V_NC   drop near-certain fillers (ask >= 0.97, player props) (RFQ finding 3).
  V_INDTAIL drop independent TAIL boosters below 0.90 ask.
  ORACLE_r  upper bound: any ticket with <= r misses rescued by removing exactly those legs.
Outputs: a4_out.json, a4_tickets.jsonl (per ticket per rule).
"""
import json, math, os, collections, statistics as st
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
FC = json.load(open(os.path.join(D, "a3_fills_curves.json")))
curves = FC["curves"]
KN = [math.log(20), math.log(300), math.log(3000)]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)


def feats(M):
    u = math.log(M)
    return [1.0, u] + [max(0.0, u - k) for k in KN]


def g(beta, M):
    # monotone envelope: running max over a grid up to M (curve can bend down past its plateau)
    best = 0.0
    m = 1.0
    while m < M:
        best = max(best, math.exp(sum(b * x for b, x in zip(beta, feats(m)))))
        m *= 1.15
    return max(best, math.exp(sum(b * x for b, x in zip(beta, feats(M)))))


def g_inv(beta, F):
    m = 1.0
    while m < 1e6:
        if g(beta, m) >= F:
            return m
        m *= 1.03
    return None  # F above plateau


def curve_for(d):
    ks = [k for k in curves if k < d]
    return curves[max(ks)] if ks else None


def stage(l):
    if l["k"] == 1:
        return "IND"
    return "SG_first" if l["rg"] == 1 else "SG_added"


def band(a):
    return "<85" if a < 0.85 else "85-90" if a < 0.90 else "90-94" if a < 0.94 else "94-97" if a < 0.97 else "97+"


# walk-forward cell offsets for waste: unique legs by (m, s, stage), cell = (cls, stage, band)
U = {}
for l in L:
    if l["y"] is None or l["a"] is None or not (0.5 <= l["a"] < 0.995):
        continue
    k = (l["m"], l["s"], stage(l))
    if k not in U:
        U[k] = l
U = sorted(U.values(), key=lambda r: r["d"])


def offsets_before(d):
    c = collections.defaultdict(lambda: [0.0, 0])
    for r in U:
        if r["d"] >= d:
            break
        cc = c[(r["cls"], stage(r), band(r["a"]))]
        cc[0] += r["y"] - r["a"]
        cc[1] += 1
    return c


OFF = {}
for d in sorted(set(t["ld"] for t in T)):
    OFF[d] = offsets_before(d)


def q_wf(l, d):
    if l["a"] is None:
        return None
    c = OFF[d].get((l["cls"], stage(l), band(l["a"])), [0.0, 0])
    return min(0.995, max(0.3, l["a"] + c[0] / (c[1] + 200)))


def waste(l, d):
    a = l["a"]
    if a is None or a >= 0.995:
        return 9.0
    q = q_wf(l, d)
    return math.log(a / q) / math.log(1 / a)


def trim(legs, target_M, order, d):
    keep = list(legs)
    if order == "low":
        rank = sorted(keep, key=lambda l: l["a"])
    elif order == "waste":
        rank = sorted(keep, key=lambda l: (-waste(l, d), l["a"]))
    elif order == "build":
        rank = sorted(keep, key=lambda l: -l["i"])
    removed = []
    M = math.prod(1 / l["a"] for l in keep)
    for l in rank:
        if M <= target_M * 1.0001 or len(keep) <= 1:
            break
        keep.remove(l)
        removed.append(l)
        M /= 1 / l["a"]
    return keep, removed, M


res = collections.defaultdict(lambda: {"tickets": 0, "won": 0, "rescued": 0, "lost_winners": 0, "stake": 0.0,
                                       "ret": 0.0, "e_ret_wf": 0.0, "e_win_wf": 0.0, "legs_removed": 0,
                                       "removed_hit": 0, "removed_miss": 0})
per = []
elig = [t for t in T if t["A"] and t["stake"] and t["contracts"] and not t["cashed"] and curve_for(t["ld"])]
for t in elig:
    legs = [l for l in byT[t["tk"]]]
    if any(l["a"] is None or l["a"] <= 0 for l in legs) or any(l["y"] is None for l in legs):
        continue
    d = t["ld"]
    beta = curve_for(d)
    F = t["contracts"] / t["stake"]
    actual_win = all(l["y"] == 1 for l in legs)
    rules = {}
    rules["ACTUAL"] = (legs, [], 1 / t["A"], F)
    Mneed = g_inv(beta, F)
    for o in ("low", "waste", "build"):
        if Mneed is None or Mneed >= 1 / t["A"]:
            rules["PN_" + o] = (legs, [], 1 / t["A"], F)
        else:
            k, r, M = trim(legs, Mneed, o, d)
            rules["PN_" + o] = (k, r, M, F)  # payout-neutral by construction (curve)
    for K in (20, 100, 300):
        if 1 / t["A"] <= K:
            rules["CAP_%d" % K] = (legs, [], 1 / t["A"], F)
        else:
            k, r, M = trim(legs, K, "waste", d)
            rules["CAP_%d" % K] = (k, r, M, g(beta, M))
    for name, pred in (("V_SGPROT", lambda l: l["cls"] == "PROT_YES" and stage(l) == "SG_added"),
                       ("V_NC", lambda l: l["a"] >= 0.97 and l["cls"] in ("YES_PROP", "NO_CEIL", "PROT_YES")),
                       ("V_INDTAIL", lambda l: l["cls"] == "TAIL" and stage(l) == "IND" and l["a"] < 0.90),
                       ("V_PROT96", lambda l: l["cls"] == "PROT_YES" and l["a"] < 0.96)):
        r = [l for l in legs if pred(l)]
        k = [l for l in legs if not pred(l)]
        if not k:
            k, r = legs, []
        M = math.prod(1 / l["a"] for l in k)
        # payout: keep the realized credit ratio when nothing removed, else curve at new posted
        Fn = F if not r else min(F * (g(beta, M) / g(beta, 1 / t["A"])), g(beta, M))
        rules[name] = (k, r, M, Fn)
    nm = sum(1 for l in legs if l["y"] == 0)
    for rr in (1, 2):
        if nm <= rr:
            k = [l for l in legs if l["y"] == 1]
            r = [l for l in legs if l["y"] == 0]
            M = math.prod(1 / l["a"] for l in k) if k else 1.0
            Fn = F if not r else min(F * (g(beta, M) / g(beta, 1 / t["A"])), g(beta, M))
            rules["ORACLE_%d" % rr] = (k, r, M, Fn)
        else:
            rules["ORACLE_%d" % rr] = (legs, [], 1 / t["A"], F)
    row = {"tk": t["tk"], "ld": d, "tag": t["tag"], "n": t["n"], "posted": 1 / t["A"], "F": F, "n_miss": nm, "rules": {}}
    for name, (k, r, M, Fn) in rules.items():
        win = all(l["y"] == 1 for l in k)
        pw = math.prod(q_wf(l, d) for l in k)
        R = res[name]
        R["tickets"] += 1
        R["won"] += int(win)
        R["rescued"] += int(win and not actual_win)
        R["lost_winners"] += int(actual_win and not win)
        R["stake"] += t["stake"]
        R["ret"] += (t["stake"] * Fn if (win and r) else (t["contracts"] if win else 0.0))
        R["e_ret_wf"] += t["stake"] * Fn * pw
        R["e_win_wf"] += pw
        R["legs_removed"] += len(r)
        R["removed_hit"] += sum(1 for l in r if l["y"] == 1)
        R["removed_miss"] += sum(1 for l in r if l["y"] == 0)
        row["rules"][name] = {"n_keep": len(k), "M": round(M, 2), "F": round(Fn, 2), "win": win, "pw": round(pw, 5)}
    per.append(row)

out = {}
for name, R in res.items():
    R2 = dict(R)
    R2["ret_per_$"] = round(R["ret"] / R["stake"], 3)
    R2["e_ret_wf_per_$"] = round(R["e_ret_wf"] / R["stake"], 3)
    R2["e_win_wf"] = round(R["e_win_wf"], 2)
    R2["stake"] = round(R["stake"], 2)
    R2["ret"] = round(R["ret"], 2)
    R2["e_ret_wf"] = round(R["e_ret_wf"], 2)
    out[name] = R2
# by posted region for PN_waste
reg = collections.defaultdict(lambda: collections.Counter())
for p in per:
    b = "<20" if p["posted"] < 20 else "20-300" if p["posted"] < 300 else "300-3k" if p["posted"] < 3000 else "3k+"
    reg[b]["n"] += 1
    for nm_ in ("ACTUAL", "PN_waste", "PN_low", "CAP_100"):
        reg[b][nm_ + "_ew"] += p["rules"][nm_]["pw"]
        reg[b][nm_ + "_keep"] += p["rules"][nm_]["n_keep"]
    reg[b]["legs"] += p["n"]
out["by_region"] = {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in sorted(reg.items())}
json.dump(out, open(os.path.join(D, "a4_out.json"), "w"), indent=1)
with open(os.path.join(D, "a4_tickets.jsonl"), "w") as fh:
    for p in per:
        fh.write(json.dumps(p) + "\n")
print(json.dumps(out, indent=1))
